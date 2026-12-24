"""Unified deterministic dispatcher for CPG-RuleCheck engine operations and benchmark cases."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cpg_rulecheck.engine.allergens import evaluate_allergens
from cpg_rulecheck.engine.auditor import audit_sku
from cpg_rulecheck.engine.color_additives import evaluate_color_additive
from cpg_rulecheck.engine.cosmetics import evaluate_cosmetic_ingredient
from cpg_rulecheck.engine.prop65 import evaluate_prop65_exposure, lookup_prop65_chemical
from cpg_rulecheck.engine.supplements import evaluate_supplement_facts
from cpg_rulecheck.engine.fda_rounding import (
    compute_atwater_calories,
    compute_drv_dv_pct,
    compute_nutrition_facts,
    compute_rdi_dv_pct,
    evaluate_simplified_format,
    round_calories,
    round_cholesterol,
    round_fat,
    round_fluoride,
    round_gram_macro,
    round_sodium,
)
from cpg_rulecheck.engine.racc import (
    analyze_container_serving,
    analyze_discrete_unit_serving,
    evaluate_nutrient_claim,
)
from cpg_rulecheck.engine.usda import compute_usda_nutrition_facts


def _op_round_calories(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return {"calories_declared": round_calories(inp["calories_raw"])}


def _op_round_fat(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    res: dict[str, Any] = {}
    if "total_fat_raw_g" in inp:
        res["total_fat_g"] = round_fat(inp["total_fat_raw_g"])
    if "saturated_fat_raw_g" in inp:
        res["saturated_fat_g"] = round_fat(inp["saturated_fat_raw_g"])
    if "trans_fat_raw_g" in inp:
        res["trans_fat_g"] = round_fat(inp["trans_fat_raw_g"])
    return res


def _op_round_sodium(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    sodium = round_sodium(inp["sodium_raw_mg"])
    res: dict[str, Any] = {"sodium_mg": sodium}
    if inp.get("include_dv", True):
        res["dv_pct"] = compute_drv_dv_pct(
            "sodium_mg",
            sodium,
            group=inp.get("group", "adults_4plus"),
            actual_amount=inp["sodium_raw_mg"],
        )
    return res


def _op_round_cholesterol(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    chol = round_cholesterol(inp["cholesterol_raw_mg"])
    res: dict[str, Any] = {"cholesterol_mg": chol}
    if inp.get("include_dv", True):
        res["dv_pct"] = compute_drv_dv_pct(
            "cholesterol_mg",
            chol,
            group=inp.get("group", "adults_4plus"),
            actual_amount=inp["cholesterol_raw_mg"],
        )
    return res


def _op_round_macros(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    field_map = {
        "total_carbohydrate_raw_g": "total_carbohydrate_g",
        "dietary_fiber_raw_g": "dietary_fiber_g",
        "total_sugars_raw_g": "total_sugars_g",
        "added_sugars_raw_g": "added_sugars_g",
        "protein_raw_g": "protein_g",
    }
    res: dict[str, Any] = {}
    for src_key, dst_key in field_map.items():
        if src_key in inp:
            res[dst_key] = round_gram_macro(inp[src_key])
    if "added_sugars_raw_g" in inp and inp.get("include_added_sugars_dv", True):
        res["added_sugars_dv_pct"] = compute_drv_dv_pct(
            "added_sugars_g",
            res["added_sugars_g"],
            actual_amount=inp["added_sugars_raw_g"],
        )
    return res


def _op_round_fluoride(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return {"fluoride_mg": round_fluoride(inp["fluoride_raw_mg"])}


def _op_round_vitamins_minerals_dv(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    group = inp.get("group", "adults_4plus")
    res: dict[str, Any] = {}
    for key, val in inp["nutrients"].items():
        res[f"{key}_dv_pct"] = compute_rdi_dv_pct(key, val, group=group)
    return res


def _op_atwater_calories(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return compute_atwater_calories(**inp)


def _op_simplified_format(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return evaluate_simplified_format(inp["nutrients"])


def _op_nutrition_facts(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return compute_nutrition_facts(
        inp["nutrients"],
        group=inp.get("group", "adults_4plus"),
        dv_basis=inp.get("dv_basis", "declared"),
    )


def _op_racc_container(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return analyze_container_serving(**inp)


def _op_racc_discrete_unit(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return analyze_discrete_unit_serving(**inp)


def _op_nutrient_claim(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return evaluate_nutrient_claim(**inp)


def _op_cosmetic_check(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return evaluate_cosmetic_ingredient(**inp)


def _op_usda_nutrition_panel(inp: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    items = inp.get("items") or [{"fdc_id": inp["fdc_id"], "grams": inp["grams"]}]
    return compute_usda_nutrition_facts(
        items,
        added_sugars_g=inp.get("added_sugars_g", 0),
        dv_basis=inp.get("dv_basis", "declared"),
        db_path=db_path,
    )


def _op_prop65_lookup(inp: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    return lookup_prop65_chemical(**inp, db_path=db_path)


def _op_prop65_check(inp: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    return evaluate_prop65_exposure(**inp, db_path=db_path)


def _op_color_check(inp: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    return evaluate_color_additive(**inp, db_path=db_path)


def _op_audit_sku(inp: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    return audit_sku(inp, db_path=db_path)


def _op_allergen_check(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return evaluate_allergens(**inp)


def _op_supplement_facts(inp: dict[str, Any], **_: Any) -> dict[str, Any]:
    return evaluate_supplement_facts(**inp)


OPERATION_HANDLERS: dict[str, Any] = {
    "round_calories": _op_round_calories,
    "round_fat": _op_round_fat,
    "round_sodium": _op_round_sodium,
    "round_cholesterol": _op_round_cholesterol,
    "round_macros": _op_round_macros,
    "round_fluoride": _op_round_fluoride,
    "round_vitamins_minerals_dv": _op_round_vitamins_minerals_dv,
    "atwater_calories": _op_atwater_calories,
    "simplified_format": _op_simplified_format,
    "nutrition_facts": _op_nutrition_facts,
    "racc_container": _op_racc_container,
    "racc_discrete_unit": _op_racc_discrete_unit,
    "nutrient_claim": _op_nutrient_claim,
    "cosmetic_check": _op_cosmetic_check,
    "usda_nutrition_panel": _op_usda_nutrition_panel,
    "prop65_lookup": _op_prop65_lookup,
    "prop65_check": _op_prop65_check,
    "color_check": _op_color_check,
    "audit_sku": _op_audit_sku,
    "allergen_check": _op_allergen_check,
    "supplement_facts": _op_supplement_facts,
}


def evaluate_case(case: dict[str, Any], *, db_path: Path | None = None) -> dict[str, Any]:
    """Execute one structured benchmark case deterministically without any LLM."""
    operation = case.get("operation")
    if not operation or operation not in OPERATION_HANDLERS:
        raise ValueError(f"Case '{case.get('id')}' has unknown or missing operation: {operation!r}")
    handler = OPERATION_HANDLERS[operation]
    return handler(case["input"], db_path=db_path)
