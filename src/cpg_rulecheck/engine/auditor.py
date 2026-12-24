"""Unified deterministic multi-rule SKU auditor for food and cosmetic formulations."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cpg_rulecheck.engine._snapshot import DEFAULT_SNAPSHOT_PATH, get_snapshot_provenance, open_readonly
from cpg_rulecheck.engine.allergens import evaluate_allergens
from cpg_rulecheck.engine.color_additives import evaluate_color_additive
from cpg_rulecheck.engine.cosmetics import evaluate_cosmetic_ingredient
from cpg_rulecheck.engine.fda_rounding import compute_nutrition_facts
from cpg_rulecheck.engine.prop65 import evaluate_prop65_exposure
from cpg_rulecheck.engine.racc import (
    analyze_container_serving,
    analyze_discrete_unit_serving,
    evaluate_nutrient_claim,
)
from cpg_rulecheck.engine.supplements import evaluate_supplement_facts
from cpg_rulecheck.engine.usda import compute_usda_nutrition_facts


def _read_provenance(db_path: Path | None) -> dict[str, Any]:
    target = db_path or DEFAULT_SNAPSHOT_PATH
    if not target.exists():
        return {"snapshot_present": False}
    conn, _ = open_readonly(target)
    try:
        meta = get_snapshot_provenance(conn)
    finally:
        conn.close()
    return {
        "snapshot_present": True,
        "manifest_sha256": meta.get("manifest_sha256"),
        "ecfr_up_to_date_as_of": meta.get("ecfr_up_to_date_as_of"),
        "prop65_csv_sha256": meta.get("sha256_p65chemicalslist.csv"),
    }


def _audit_food_sku(sku: dict[str, Any], db_path: Path | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    details: dict[str, Any] = {}
    findings: list[dict[str, Any]] = []
    default_daily_g: float | None = sku.get("daily_intake_g") or sku.get("serving_weight_g")

    if sku.get("usda_items"):
        panel = compute_usda_nutrition_facts(
            sku["usda_items"],
            added_sugars_g=sku.get("added_sugars_g", 0),
            dv_basis=sku.get("dv_basis", "declared"),
            db_path=db_path,
        )
        details["nutrition_facts"] = panel
        default_daily_g = default_daily_g or panel.get("serving_weight_g")
        findings.append(
            {
                "layer": "nutrition_facts_usda",
                "target": sku.get("name", "recipe"),
                "compliant": True,
                "severity": "pass",
                "rule": "21 CFR 101.9 & USDA FDC",
                "summary": f"{panel.get('calories_declared')} kcal/serving ({panel.get('serving_weight_g')} g raw USDA sum)",
            }
        )
    elif sku.get("nutrients"):
        panel = compute_nutrition_facts(
            sku["nutrients"],
            group=sku.get("group", "adults_4plus"),
            dv_basis=sku.get("dv_basis", "declared"),
        )
        details["nutrition_facts"] = panel
        findings.append(
            {
                "layer": "nutrition_facts",
                "target": sku.get("name", "recipe"),
                "compliant": True,
                "severity": "pass",
                "rule": "21 CFR 101.9",
                "summary": f"{panel.get('calories_declared')} kcal/serving",
            }
        )

    if sku.get("container"):
        racc_res = analyze_container_serving(**sku["container"])
        details["racc_container"] = racc_res
        findings.append(
            {
                "layer": "racc_serving",
                "target": sku["container"].get("category_key", "container"),
                "compliant": True,
                "severity": "info" if racc_res.get("dual_column_required") else "pass",
                "rule": racc_res.get("rule", "21 CFR 101.12(b)"),
                "summary": (
                    f"{racc_res.get('servings_per_container')} servings/container; "
                    f"dual_column_required={racc_res.get('dual_column_required')}"
                ),
            }
        )

    if sku.get("discrete_unit"):
        unit_res = analyze_discrete_unit_serving(**sku["discrete_unit"])
        details["racc_discrete_unit"] = unit_res
        findings.append(
            {
                "layer": "racc_discrete_unit",
                "target": "unit_serving",
                "compliant": True,
                "severity": "info" if unit_res.get("dual_column_required") else "pass",
                "rule": unit_res.get("rule", "21 CFR 101.9(b)"),
                "summary": f"dual_column_required={unit_res.get('dual_column_required')}",
            }
        )

    claim_results: list[dict[str, Any]] = []
    for claim_req in sku.get("claims", []):
        cres = evaluate_nutrient_claim(**claim_req)
        claim_results.append(cres)
        allowed = bool(cres.get("allowed", False))
        findings.append(
            {
                "layer": "nutrient_claim",
                "target": claim_req.get("claim", "claim"),
                "compliant": allowed,
                "severity": "pass" if allowed else "fail",
                "rule": cres.get("rule", "21 CFR 101"),
                "summary": cres.get("reason", f"allowed={allowed}"),
            }
        )
    if claim_results:
        details["claims"] = claim_results

    color_results: list[dict[str, Any]] = []
    is_std = bool(sku.get("is_standardized_food", False))
    for col in sku.get("color_additives", []):
        col_req = {"color_name": col} if isinstance(col, str) else dict(col)
        col_req.setdefault("domain", "food")
        col_req.setdefault("is_standardized_food", is_std)
        res = evaluate_color_additive(**col_req, db_path=db_path)
        color_results.append(res)
        allowed = bool(res.get("allowed", False))
        has_warn = bool(res.get("warnings"))
        findings.append(
            {
                "layer": "color_additive",
                "target": res.get("color", col_req["color_name"]),
                "compliant": allowed,
                "severity": "fail" if not allowed else ("warn" if has_warn else "pass"),
                "rule": res.get("rule", "21 CFR 73/74"),
                "summary": res.get("reason") or ("; ".join(res.get("warnings", [])) or res.get("status", "")),
            }
        )
    if color_results:
        details["color_additives"] = color_results

    p65_results = _audit_prop65_list(
        sku.get("prop65_analytes", []),
        default_daily_g=default_daily_g,
        default_route="oral",
        default_form=sku.get("product_type", "food"),
        db_path=db_path,
        findings=findings,
    )
    if p65_results:
        details["prop65"] = p65_results

    if sku.get("ingredients") is not None:
        all_res = evaluate_allergens(
            ingredients=sku["ingredients"],
            contains_statement=sku.get("contains_statement"),
            advisory_statement=sku.get("advisory_statement"),
        )
        details["allergens"] = all_res
        compliant = bool(all_res["compliant"])
        summary = (
            "; ".join(all_res["issues"])
            if not compliant
            else f"{len(all_res['detected_allergens'])} Big 9 detected ({all_res['recommended_contains_statement']})"
        )
        findings.append(
            {
                "layer": "big9_allergens",
                "target": sku.get("name", "ingredients"),
                "compliant": compliant,
                "severity": "pass" if compliant else "fail",
                "rule": all_res["rule"],
                "summary": summary,
            }
        )

    return details, findings


def _audit_cosmetic_sku(sku: dict[str, Any], db_path: Path | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    details: dict[str, Any] = {}
    findings: list[dict[str, Any]] = []
    cos_cat = str(sku.get("cosmetic_category", "general"))
    is_aerosol = bool(sku.get("is_aerosol", "aerosol" in cos_cat.lower()))
    is_eye = bool(sku.get("is_eye_area", "eye" in cos_cat.lower()))
    is_lip = bool(sku.get("is_lip_product", "lip" in cos_cat.lower()))

    p700_results: list[dict[str, Any]] = []
    for ing in sku.get("ingredients", []):
        ing_req = {"ingredient": ing} if isinstance(ing, str) else dict(ing)
        ing_req.setdefault("product_type", cos_cat)
        ing_req.setdefault("is_aerosol", is_aerosol)
        res = evaluate_cosmetic_ingredient(**ing_req)
        p700_results.append(res)
        allowed = bool(res.get("allowed", res.get("compliant_as_cosmetic_only", True)))
        findings.append(
            {
                "layer": "part700_cosmetics",
                "target": ing_req["ingredient"],
                "compliant": allowed,
                "severity": "pass" if allowed else "fail",
                "rule": res.get("rule", "21 CFR Part 700"),
                "summary": res.get("reason", res.get("status", "")),
            }
        )
    if p700_results:
        details["part700"] = p700_results

    color_results: list[dict[str, Any]] = []
    for col in sku.get("color_additives", []):
        col_req = {"color_name": col} if isinstance(col, str) else dict(col)
        col_req.setdefault("domain", "cosmetic")
        col_req.setdefault("product_category", cos_cat)
        col_req.setdefault("is_eye_area", is_eye)
        col_req.setdefault("is_lip_product", is_lip)
        res = evaluate_color_additive(**col_req, db_path=db_path)
        color_results.append(res)
        allowed = bool(res.get("allowed", False))
        has_warn = bool(res.get("warnings"))
        findings.append(
            {
                "layer": "color_additive",
                "target": res.get("color", col_req["color_name"]),
                "compliant": allowed,
                "severity": "fail" if not allowed else ("warn" if has_warn else "pass"),
                "rule": res.get("rule", "21 CFR 73/74 Subpart C"),
                "summary": res.get("reason") or ("; ".join(res.get("warnings", [])) or res.get("status", "")),
            }
        )
    if color_results:
        details["color_additives"] = color_results

    default_route = "oral" if is_lip else ("inhalation" if is_aerosol else "dermal")
    default_form = "aerosol_spray" if is_aerosol else f"{cos_cat}_cosmetic"
    p65_results = _audit_prop65_list(
        sku.get("prop65_analytes", []),
        default_daily_g=sku.get("daily_intake_g"),
        default_route=default_route,
        default_form=default_form,
        db_path=db_path,
        findings=findings,
    )
    if p65_results:
        details["prop65"] = p65_results

    return details, findings


def _audit_prop65_list(
    analytes: list[dict[str, Any]],
    *,
    default_daily_g: float | None,
    default_route: str,
    default_form: str,
    db_path: Path | None,
    findings: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    results: list[dict[str, Any]] = []
    for item in analytes:
        req = dict(item)
        if default_daily_g is not None and not any(
            k in req for k in ("daily_intake_g", "serving_size_g", "exposure_ug_day", "oral_exposure_ug_day")
        ):
            req["daily_intake_g"] = default_daily_g
        req.setdefault("route", default_route)
        req.setdefault("product_form", default_form)
        res = evaluate_prop65_exposure(**req, db_path=db_path)
        results.append(res)
        warn_req = bool(res.get("warning_required", False))
        enjoined = bool(res.get("enforcement_enjoined", False))
        if warn_req:
            summary = (
                f"Exposure {res.get('exposure_ug_day')} ug/day exceeds {res.get('governing_endpoint', 'Safe Harbor')} "
                f"({res.get('strictest_limit_ug_day')} ug/day) -> Prop 65 warning required"
            )
            sev = "fail"
        elif enjoined:
            summary = res.get("injunction_note") or res.get("status", "")
            sev = "info"
        else:
            summary = f"{res.get('status')} (exposure={res.get('exposure_ug_day', 0)} ug/day)"
            sev = "pass"
        findings.append(
            {
                "layer": "prop65",
                "target": res.get("chemical", req.get("chemical", "analyte")),
                "compliant": not warn_req,
                "severity": sev,
                "rule": res.get("rule", "CA Prop 65"),
                "summary": summary,
            }
        )
    return results


def _audit_supplement_sku(sku: dict[str, Any], db_path: Path | None) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    details: dict[str, Any] = {}
    findings: list[dict[str, Any]] = []

    supp_payload = dict(sku.get("supplement_facts") or {})
    if not supp_payload and any(k in sku for k in ("b2_nutrients", "other_ingredients", "proprietary_blends")):
        for key in (
            "serving_size",
            "b2_nutrients",
            "declared_b2_order",
            "vitamin_d_unit",
            "other_ingredients",
            "proprietary_blends",
            "source_weights_check",
            "group",
        ):
            if key in sku:
                supp_payload[key] = sku[key]

    if supp_payload:
        sres = evaluate_supplement_facts(**supp_payload)
        details["supplement_facts"] = sres
        compliant = bool(sres["compliant"])
        summary = (
            "; ".join(sres["issues"])
            if not compliant
            else f"{len(sres['declared_b2_ingredients'])} (b)(2) + {len(sres['other_dietary_ingredients'])} (b)(3) + {len(sres['proprietary_blends'])} blends"
        )
        findings.append(
            {
                "layer": "supplement_facts",
                "target": sku.get("name", "supplement"),
                "compliant": compliant,
                "severity": "pass" if compliant else "fail",
                "rule": sres["rule"],
                "summary": summary,
            }
        )

    color_results: list[dict[str, Any]] = []
    for col in sku.get("color_additives", []):
        col_req = {"color_name": col} if isinstance(col, str) else dict(col)
        col_req.setdefault("domain", "dietary_supplement")
        res = evaluate_color_additive(**col_req, db_path=db_path)
        color_results.append(res)
        allowed = bool(res.get("allowed", False))
        has_warn = bool(res.get("warnings"))
        findings.append(
            {
                "layer": "color_additive",
                "target": res.get("color", col_req["color_name"]),
                "compliant": allowed,
                "severity": "fail" if not allowed else ("warn" if has_warn else "pass"),
                "rule": res.get("rule", "21 CFR 73/74 Subpart A"),
                "summary": res.get("reason") or ("; ".join(res.get("warnings", [])) or res.get("status", "")),
            }
        )
    if color_results:
        details["color_additives"] = color_results

    p65_results = _audit_prop65_list(
        sku.get("prop65_analytes", []),
        default_daily_g=sku.get("daily_intake_g") or sku.get("serving_weight_g"),
        default_route="oral",
        default_form="supplement",
        db_path=db_path,
        findings=findings,
    )
    if p65_results:
        details["prop65"] = p65_results

    if sku.get("ingredients") is not None:
        all_res = evaluate_allergens(
            ingredients=sku["ingredients"],
            contains_statement=sku.get("contains_statement"),
            advisory_statement=sku.get("advisory_statement"),
        )
        details["allergens"] = all_res
        compliant = bool(all_res["compliant"])
        summary = (
            "; ".join(all_res["issues"])
            if not compliant
            else f"{len(all_res['detected_allergens'])} Big 9 detected ({all_res['recommended_contains_statement']})"
        )
        findings.append(
            {
                "layer": "big9_allergens",
                "target": sku.get("name", "ingredients"),
                "compliant": compliant,
                "severity": "pass" if compliant else "fail",
                "rule": all_res["rule"],
                "summary": summary,
            }
        )

    return details, findings


def audit_sku(sku: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    """Run all applicable deterministic compliance checks for food, supplement, or cosmetic SKUs."""
    ptype = str(sku.get("product_type", "food")).strip().lower()
    if ptype in ("food", "beverage"):
        details, findings = _audit_food_sku(sku, db_path)
    elif ptype in ("dietary_supplement", "supplement", "supplements"):
        details, findings = _audit_supplement_sku(sku, db_path)
    elif ptype in ("cosmetic", "cosmetics", "personal_care"):
        details, findings = _audit_cosmetic_sku(sku, db_path)
    else:
        raise ValueError(f"Unsupported product_type {ptype!r}; expected 'food', 'supplement', or 'cosmetic'")

    overall_compliant = all(bool(f["compliant"]) for f in findings)
    return {
        "sku_name": sku.get("name", "unnamed-sku"),
        "product_type": ptype,
        "overall_compliant": overall_compliant,
        "findings_count": len(findings),
        "failed_count": sum(1 for f in findings if not f["compliant"]),
        "findings": findings,
        "results": details,
        "provenance": {
            "engine": "CPG-RuleCheck",
            "deterministic": True,
            "llm_calls": 0,
            **_read_provenance(db_path),
        },
    }


def render_audit_markdown(audit_result: dict[str, Any]) -> str:
    """Format an audit_sku() payload into a clean client-ready Markdown report."""
    status_label = "COMPLIANT (NO BLOCKERS)" if audit_result["overall_compliant"] else "ACTION REQUIRED"
    lines = [
        f"# CPG-RuleCheck Compliance Audit: {audit_result['sku_name']}",
        "",
        f"- **Product Type:** `{audit_result['product_type']}`",
        f"- **Overall Status:** **{status_label}** (`{audit_result['failed_count']}` failing checks out of `{audit_result['findings_count']}`)",
        f"- **Engine:** `CPG-RuleCheck` (`0` LLM calls, 100% deterministic)",
    ]
    prov = audit_result.get("provenance", {})
    if prov.get("ecfr_up_to_date_as_of"):
        lines.append(f"- **eCFR Title 21 Currency:** `{prov['ecfr_up_to_date_as_of']}`")
    if prov.get("manifest_sha256"):
        lines.append(f"- **Snapshot Manifest SHA-256:** `{prov['manifest_sha256'][:16]}...`")

    lines.extend(["", "## Deterministic Findings", "", "| Layer | Target | Status | Rule Citation | Summary |", "| :--- | :--- | :---: | :--- | :--- |"])
    for f in audit_result.get("findings", []):
        badge = f["severity"].upper()
        lines.append(
            f"| `{f['layer']}` | {f['target']} | **{badge}** | `{f['rule']}` | {f['summary']} |"
        )

    nf = audit_result.get("results", {}).get("nutrition_facts")
    if nf:
        lines.extend(
            [
                "",
                "## Computed Nutrition Facts (`21 CFR § 101.9`)",
                "",
                f"- **Calories:** `{nf.get('calories_declared')}` kcal | **Total Fat:** `{nf.get('total_fat_g')}` g ({nf.get('total_fat_dv_pct')}% DV) | **Sodium:** `{nf.get('sodium_mg')}` mg ({nf.get('sodium_dv_pct')}% DV)",
                f"- **Total Carb:** `{nf.get('total_carbohydrate_g')}` g | **Dietary Fiber:** `{nf.get('dietary_fiber_g')}` g | **Total Sugars:** `{nf.get('total_sugars_g')}` g | **Protein:** `{nf.get('protein_g')}` g",
                f"- **Vitamin D:** `{nf.get('vitamin_d_dv_pct')}%` | **Calcium:** `{nf.get('calcium_dv_pct')}%` | **Iron:** `{nf.get('iron_dv_pct')}%` | **Potassium:** `{nf.get('potassium_dv_pct')}%`",
            ]
        )

    sf = audit_result.get("results", {}).get("supplement_facts")
    if sf:
        lines.extend(["", f"## Supplement Facts (`21 CFR § 101.36` — Serving Size: `{sf.get('serving_size')}`)", ""])
        for row in sf.get("declared_b2_ingredients", []):
            lines.append(f"- `{row['key']}`: `{row['amount_declared']} {row['unit']}` (**{row['dv_display']}** DV)")
        for item in sf.get("other_dietary_ingredients", []):
            part_note = f" ({item['plant_part']})" if item.get("plant_part") else ""
            lines.append(f"- `{item['name']}{part_note}`: `{item.get('amount')} {item.get('unit')}` (`*` DV not established)")
        for blend in sf.get("proprietary_blends", []):
            lines.append(f"- **{blend['name']}**: `{blend['declared_total_mg']} mg` ({blend['components_count']} ingredients, `*` DV not established)")

    lines.append("")
    return "\n".join(lines)
