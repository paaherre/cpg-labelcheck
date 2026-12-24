"""Deterministic California Proposition 65 (OEHHA) chemical lookup & exposure auditor."""

from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Any

from cpg_rulecheck.engine._snapshot import get_snapshot_provenance, open_readonly
from cpg_rulecheck.engine.fda_rounding import _clean_number, to_decimal

# Common CPG / laboratory aliases mapped to exact OEHHA Prop 65 chemical names
_PROP65_ALIASES: dict[str, str] = {
    "lead": "Lead",
    "pb": "Lead",
    "lead_and_lead_compounds": "Lead",
    "cadmium": "Cadmium",
    "cd": "Cadmium",
    "arsenic": "Arsenic (inorganic arsenic compounds)",
    "inorganic_arsenic": "Arsenic (inorganic arsenic compounds)",
    "as": "Arsenic (inorganic arsenic compounds)",
    "mercury": "Mercury and mercury compounds",
    "hg": "Mercury and mercury compounds",
    "methylmercury": "Methyl mercury",
    "methyl_mercury": "Methyl mercury",
    "acrylamide": "Acrylamide",
    "titanium_dioxide": "Titanium dioxide (airborne, unbound particles of respirable size)",
    "tio2": "Titanium dioxide (airborne, unbound particles of respirable size)",
    "ci_77891": "Titanium dioxide (airborne, unbound particles of respirable size)",
    "bpa": "Bisphenol A (BPA)",
    "bisphenol_a": "Bisphenol A (BPA)",
    "bps": "Bisphenol S (BPS)",
    "bisphenol_s": "Bisphenol S (BPS)",
    "dehp": "Di(2-ethylhexyl)phthalate (DEHP)",
    "di_2_ethylhexyl_phthalate": "Di(2-ethylhexyl)phthalate (DEHP)",
    "benzene": "Benzene",
    "toluene": "Toluene",
    "chloroform": "Chloroform",
    "formaldehyde": "Formaldehyde (gas)",
    "1_4_dioxane": "1,4-Dioxane",
    "dioxane": "1,4-Dioxane",
    "pfoa": "Perfluorooctanoic acid (PFOA)",
    "pfos": "Perfluorooctane sulfonate (PFOS)",
    "chlorpyrifos": "Chlorpyrifos",
    "hydrazobenzene": "Hydrazobenzene (1,2-Diphenylhydrazine)",
    "1_2_diphenylhydrazine": "Hydrazobenzene (1,2-Diphenylhydrazine)",
    "asbestos": "Asbestos",
    "zineb": "Zineb",
}

_AIRBORNE_FORMS = frozenset({"aerosol_spray", "aerosol", "loose_powder", "powder_cosmetic", "airborne_powder"})


def _norm_key(raw: str) -> str:
    cleaned = raw.strip().lower()
    for ch in ("-", "/", ",", "(", ")", "'", "."):
        cleaned = cleaned.replace(ch, " ")
    return "_".join(cleaned.split())


def lookup_prop65_chemical(
    chemical: str,
    *,
    cas_no: str | None = None,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Query OEHHA Prop 65 chemical status and NSRL/MADL safe harbors from SQLite."""
    conn, _ = open_readonly(db_path)
    try:
        meta = get_snapshot_provenance(conn)
        rows: list[tuple[Any, ...]] = []
        if cas_no:
            cas_clean = cas_no.strip()
            if cas_clean and not set(cas_clean) <= {"-"}:
                rows = conn.execute(
                    """
                    SELECT raw_name, canonical_name, parent_chemical, toxicity_types,
                           listing_mechanism, cas_no, date_listed, is_delisted, delisted_date
                    FROM prop65_chemicals
                    WHERE cas_no = ? OR cas_no LIKE ?
                    """,
                    (cas_clean, f"%{cas_clean}%"),
                ).fetchall()

        alias_target = _PROP65_ALIASES.get(_norm_key(chemical), chemical.strip())
        if not rows:
            rows = conn.execute(
                """
                SELECT raw_name, canonical_name, parent_chemical, toxicity_types,
                       listing_mechanism, cas_no, date_listed, is_delisted, delisted_date
                FROM prop65_chemicals
                WHERE LOWER(canonical_name) = LOWER(?)
                """,
                (alias_target,),
            ).fetchall()

        if not rows:
            rows = conn.execute(
                """
                SELECT raw_name, canonical_name, parent_chemical, toxicity_types,
                       listing_mechanism, cas_no, date_listed, is_delisted, delisted_date
                FROM prop65_chemicals
                WHERE LOWER(canonical_name) LIKE LOWER(?)
                ORDER BY is_delisted ASC, LENGTH(canonical_name) ASC
                """,
                (f"%{alias_target}%",),
            ).fetchall()

        if not rows:
            return {
                "query": chemical,
                "listed": False,
                "is_delisted": False,
                "canonical_name": alias_target,
                "toxicity_types": [],
                "safe_harbors": [],
                "snapshot_sha256": meta.get("manifest_sha256"),
            }

        active_rows = [r for r in rows if int(r[7]) == 0]
        selected_rows = active_rows if active_rows else rows
        canonical_name = str(selected_rows[0][1])

        sh_rows = conn.execute(
            """
            SELECT threshold_type, limit_ug_day, unit, route, subpopulation, qualifier, raw_text
            FROM prop65_safe_harbors
            WHERE LOWER(chemical_name) = LOWER(?)
            ORDER BY threshold_type ASC, limit_ug_day ASC
            """,
            (canonical_name,),
        ).fetchall()
    finally:
        conn.close()

    toxicity_endpoints: list[str] = []
    seen_tox: set[str] = set()
    cas_values: list[str] = []
    for r in selected_rows:
        for tok in str(r[3]).split(","):
            clean_tok = tok.strip()
            if clean_tok and clean_tok not in seen_tox:
                seen_tox.add(clean_tok)
                toxicity_endpoints.append(clean_tok)
        cas_val = str(r[5]).strip()
        if cas_val and not set(cas_val) <= {"-"} and cas_val not in cas_values:
            cas_values.append(cas_val)

    safe_harbors = [
        {
            "threshold_type": str(r[0]),
            "limit_ug_day": r[1],
            "unit": str(r[2]),
            "route": str(r[3]),
            "subpopulation": str(r[4]),
            "qualifier": str(r[5]),
            "raw_text": str(r[6]),
        }
        for r in sh_rows
    ]
    all_delisted = not active_rows
    return {
        "query": chemical,
        "listed": not all_delisted,
        "is_delisted": all_delisted,
        "delisted_date": str(selected_rows[0][8]) if all_delisted else "",
        "canonical_name": canonical_name,
        "cas_no": cas_values[0] if cas_values else "",
        "toxicity_types": toxicity_endpoints,
        "safe_harbors": safe_harbors,
        "snapshot_sha256": meta.get("manifest_sha256"),
    }


def _compute_daily_ug(
    *,
    ppm: float | None,
    ppb: float | None,
    daily_intake_g: float | None,
    serving_size_g: float | None,
    servings_per_day: float,
    exposure_ug_day: float | None,
) -> tuple[Decimal, float | None]:
    """Compute exact daily exposure in ug/day from concentration and daily product intake."""
    if exposure_ug_day is not None:
        dose = to_decimal(exposure_ug_day)
        if dose < 0:
            raise ValueError(f"exposure_ug_day cannot be negative, got {exposure_ug_day}")
        return dose, daily_intake_g

    if daily_intake_g is None:
        if serving_size_g is None:
            raise ValueError("Provide either exposure_ug_day, daily_intake_g, or serving_size_g")
        eff_intake = to_decimal(serving_size_g) * to_decimal(servings_per_day)
    else:
        eff_intake = to_decimal(daily_intake_g)

    if eff_intake <= 0:
        raise ValueError(f"Daily intake grams must be positive, got {eff_intake}")

    if ppm is not None:
        conc_ppm = to_decimal(ppm)
    elif ppb is not None:
        conc_ppm = to_decimal(ppb) / Decimal("1000")
    else:
        raise ValueError("Provide ppm, ppb, or exposure_ug_day")

    if conc_ppm < 0:
        raise ValueError("Concentration cannot be negative")

    # 1 ppm = 1 ug analyte per gram of product
    return conc_ppm * eff_intake, _clean_number(eff_intake)


def _route_matches(sh_route: str, target_route: str) -> bool:
    if sh_route == "general" or sh_route == target_route:
        return True
    if sh_route == "except_inhalation" and target_route != "inhalation":
        return True
    if sh_route == "oral_and_inhalation" and target_route in ("oral", "inhalation"):
        return True
    return False


def _select_route_limits(
    safe_harbors: list[dict[str, Any]],
    *,
    route: str,
    subpopulation: str,
) -> tuple[Decimal | None, Decimal | None, list[dict[str, Any]]]:
    """Select the tightest applicable MADL and NSRL (ug/day) for route + subpopulation."""
    matched: list[dict[str, Any]] = []
    for sh in safe_harbors:
        if sh["unit"] != "ug/day" or sh["limit_ug_day"] is None:
            continue
        if not _route_matches(sh["route"], route):
            continue
        if sh["subpopulation"] not in (subpopulation, "general"):
            continue
        # BPA 3 ug/day MADL applies strictly to dermal exposure from solid materials
        if "dermal exposure from solid materials" in sh.get("qualifier", "").lower() and route != "dermal":
            continue
        matched.append(sh)

    # Prefer exact subpopulation rows over general rows when both exist for same threshold/route
    specific_subpops = {sh["threshold_type"] for sh in matched if sh["subpopulation"] == subpopulation}
    filtered = [
        sh
        for sh in matched
        if sh["subpopulation"] == subpopulation or sh["threshold_type"] not in specific_subpops
    ]

    madls = [to_decimal(sh["limit_ug_day"]) for sh in filtered if sh["threshold_type"] == "MADL"]
    nsrls = [to_decimal(sh["limit_ug_day"]) for sh in filtered if sh["threshold_type"] == "NSRL"]
    return (min(madls) if madls else None), (min(nsrls) if nsrls else None), filtered


def evaluate_prop65_exposure(
    *,
    chemical: str,
    cas_no: str | None = None,
    ppm: float | None = None,
    ppb: float | None = None,
    daily_intake_g: float | None = None,
    serving_size_g: float | None = None,
    servings_per_day: float = 1.0,
    exposure_ug_day: float | None = None,
    oral_exposure_ug_day: float | None = None,
    inhalation_exposure_ug_day: float | None = None,
    route: str = "oral",
    subpopulation: str = "adult",
    product_form: str = "food",
    airborne_unbound_respirable: bool = False,
    respect_injunctions: bool = True,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Deterministically evaluate California Prop 65 Safe Harbor compliance & exposure."""
    info = lookup_prop65_chemical(chemical, cas_no=cas_no, db_path=db_path)
    norm_route = route.strip().lower()
    norm_form = product_form.strip().lower()
    norm_subpop = subpopulation.strip().lower()

    if not info["listed"] and not info["is_delisted"]:
        return {
            "chemical": chemical,
            "listed": False,
            "warning_required": False,
            "status": "not_listed",
            "rule": "CA Health & Safety Code § 25249.8 (OEHHA Prop 65 List)",
            "snapshot_sha256": info["snapshot_sha256"],
        }

    if info["is_delisted"]:
        return {
            "chemical": info["canonical_name"],
            "listed": False,
            "is_delisted": True,
            "delisted_date": info["delisted_date"],
            "warning_required": False,
            "status": "delisted_not_subject",
            "rule": "CA OEHHA Prop 65 List (Delisted)",
            "snapshot_sha256": info["snapshot_sha256"],
        }

    canon = info["canonical_name"]
    is_tio2 = "Titanium dioxide" in canon
    is_airborne = airborne_unbound_respirable or (norm_form in _AIRBORNE_FORMS)
    if is_tio2 and not is_airborne:
        return {
            "chemical": canon,
            "listed": True,
            "warning_required": False,
            "status": "not_airborne_unbound_form",
            "rule": "CA OEHHA Prop 65 Listing (airborne, unbound particles of respirable size only)",
            "reason": "Listing does not apply to bound TiO2 in creams, lotions, coatings, or solid foods.",
            "snapshot_sha256": info["snapshot_sha256"],
        }

    # Multi-route additive exposure check (OEHHA Footnote a / 27 CCR §§ 25703, 25801)
    if oral_exposure_ug_day is not None and inhalation_exposure_ug_day is not None:
        oral_d = to_decimal(oral_exposure_ug_day)
        inh_d = to_decimal(inhalation_exposure_ug_day)
        madl_oral, nsrl_oral, _ = _select_route_limits(info["safe_harbors"], route="oral", subpopulation=norm_subpop)
        madl_inh, nsrl_inh, _ = _select_route_limits(info["safe_harbors"], route="inhalation", subpopulation=norm_subpop)
        ratios: dict[str, Decimal] = {}
        if madl_oral and madl_inh:
            ratios["MADL"] = (oral_d / madl_oral) + (inh_d / madl_inh)
        if nsrl_oral and nsrl_inh:
            ratios["NSRL"] = (oral_d / nsrl_oral) + (inh_d / nsrl_inh)
        if not ratios:
            raise ValueError(f"Multi-route safe harbors missing for {canon}")
        max_endpoint, max_ratio = max(ratios.items(), key=lambda kv: kv[1])
        exceeds = max_ratio > Decimal("1")
        return {
            "chemical": canon,
            "cas_no": info["cas_no"],
            "listed": True,
            "warning_required": exceeds,
            "status": "warning_required" if exceeds else "within_safe_harbor",
            "evaluation_mode": "multi_route_additive",
            "oral_exposure_ug_day": _clean_number(oral_d),
            "inhalation_exposure_ug_day": _clean_number(inh_d),
            "governing_endpoint": max_endpoint,
            "combined_dose_ratio": float(round(max_ratio, 4)),
            "rule": "27 CCR §§ 25703, 25801 & OEHHA Note (a) multi-route sum",
            "snapshot_sha256": info["snapshot_sha256"],
        }

    dose_ug_day, eff_intake = _compute_daily_ug(
        ppm=ppm,
        ppb=ppb,
        daily_intake_g=daily_intake_g,
        serving_size_g=serving_size_g,
        servings_per_day=servings_per_day,
        exposure_ug_day=exposure_ug_day,
    )

    madl, nsrl, matched_sh = _select_route_limits(info["safe_harbors"], route=norm_route, subpopulation=norm_subpop)
    candidates = [x for x in (madl, nsrl) if x is not None]

    if not candidates:
        warning_req = dose_ug_day > Decimal("0")
        return {
            "chemical": canon,
            "cas_no": info["cas_no"],
            "listed": True,
            "toxicity_types": info["toxicity_types"],
            "route": norm_route,
            "exposure_ug_day": _clean_number(dose_ug_day),
            "daily_intake_g": eff_intake,
            "madl_ug_day": None,
            "nsrl_ug_day": None,
            "strictest_limit_ug_day": None,
            "warning_required": warning_req,
            "status": "listed_no_safe_harbor_published",
            "rule": "CA Health & Safety Code § 25249.6 (no OEHHA Safe Harbor published for route)",
            "snapshot_sha256": info["snapshot_sha256"],
        }

    strictest = min(candidates)
    if madl is not None and strictest == madl:
        governing_type = "MADL"
    else:
        governing_type = "NSRL"

    exceeds_limit = dose_ug_day > strictest
    margin_ratio = float(round(dose_ug_day / strictest, 4))

    # Federal First Amendment permanent injunctions (2025) tracked explicitly
    injunction_note = ""
    enforcement_enjoined = False
    if respect_injunctions:
        if canon == "Acrylamide" and norm_route == "oral" and norm_form in ("food", "beverage"):
            enforcement_enjoined = True
            injunction_note = (
                "CalChamber v. Bonta (E.D. Cal. May 2025): permanent injunction bars Prop 65 "
                "cancer warnings for dietary acrylamide in foods and beverages."
            )
        elif is_tio2 and "cosmetic" in norm_form:
            enforcement_enjoined = True
            injunction_note = (
                "PCPC v. Bonta (E.D. Cal. Aug 2025): permanent injunction bars Prop 65 "
                "cancer warnings for airborne titanium dioxide in cosmetics."
            )

    warning_required = False if enforcement_enjoined else exceeds_limit
    if enforcement_enjoined:
        status = "listed_enforcement_enjoined"
    elif exceeds_limit:
        status = "warning_required"
    else:
        status = "within_safe_harbor"

    return {
        "chemical": canon,
        "cas_no": info["cas_no"],
        "listed": True,
        "toxicity_types": info["toxicity_types"],
        "route": norm_route,
        "subpopulation": norm_subpop,
        "product_form": norm_form,
        "exposure_ug_day": _clean_number(dose_ug_day),
        "daily_intake_g": eff_intake,
        "madl_ug_day": _clean_number(madl) if madl is not None else None,
        "nsrl_ug_day": _clean_number(nsrl) if nsrl is not None else None,
        "strictest_limit_ug_day": _clean_number(strictest),
        "governing_endpoint": governing_type,
        "margin_ratio": margin_ratio,
        "exceeds_safe_harbor": exceeds_limit,
        "enforcement_enjoined": enforcement_enjoined,
        "injunction_note": injunction_note,
        "warning_required": warning_required,
        "status": status,
        "matched_safe_harbors": len(matched_sh),
        "rule": "27 CCR §§ 25705, 25805 (OEHHA Prop 65 Safe Harbor)",
        "snapshot_sha256": info["snapshot_sha256"],
    }
