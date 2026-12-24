"""Deterministic 21 CFR §101.36 Dietary Supplement Facts auditor (0% LLMs)."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from cpg_rulecheck.engine.fda_rounding import (
    DRVS,
    RDIS,
    Number,
    _clean_number,
    round_calories,
    round_cholesterol,
    round_fat,
    round_fluoride,
    round_gram_macro,
    round_sodium,
    to_decimal,
)

# Exact mandatory vertical order for (b)(2) vitamins & minerals under 21 CFR §101.36(b)(2)(i)(B)
SUPPLEMENT_VITAMIN_MINERAL_ORDER: tuple[str, ...] = (
    "vitamin_a_mcg",
    "vitamin_c_mg",
    "vitamin_d_mcg",
    "vitamin_e_mg",
    "vitamin_k_mcg",
    "thiamin_mg",
    "riboflavin_mg",
    "niacin_mg",
    "vitamin_b6_mg",
    "folate_mcg",
    "vitamin_b12_mcg",
    "biotin_mcg",
    "pantothenic_acid_mg",
    "choline_mg",
    "calcium_mg",
    "iron_mg",
    "phosphorus_mg",
    "iodine_mcg",
    "magnesium_mg",
    "zinc_mg",
    "selenium_mcg",
    "copper_mg",
    "manganese_mg",
    "chromium_mcg",
    "molybdenum_mcg",
    "chloride_mg",
    "sodium_mg",
    "potassium_mg",
    "fluoride_mg",
)

_MACRO_ROUNDERS: dict[str, tuple[Any, str]] = {
    "calories": (round_calories, "kcal"),
    "total_fat_g": (round_fat, "g"),
    "saturated_fat_g": (round_fat, "g"),
    "trans_fat_g": (round_fat, "g"),
    "cholesterol_mg": (round_cholesterol, "mg"),
    "sodium_mg": (round_sodium, "mg"),
    "total_carbohydrate_g": (round_gram_macro, "g"),
    "dietary_fiber_g": (round_gram_macro, "g"),
    "total_sugars_g": (round_gram_macro, "g"),
    "added_sugars_g": (round_gram_macro, "g"),
    "protein_g": (round_gram_macro, "g"),
}

_DRV_KEY_MAP = {
    "total_fat_g": "total_fat_g",
    "saturated_fat_g": "saturated_fat_g",
    "cholesterol_mg": "cholesterol_mg",
    "sodium_mg": "sodium_mg",
    "total_carbohydrate_g": "total_carbohydrate_g",
    "dietary_fiber_g": "dietary_fiber_g",
    "added_sugars_g": "added_sugars_g",
    "protein_g": "protein_g",
}

# Common botanicals subject to 21 CFR §101.4(h) & §101.36(d) plant-part naming
_BOTANICAL_KEYWORDS: tuple[str, ...] = (
    "ashwagandha",
    "withania",
    "ginseng",
    "turmeric",
    "echinacea",
    "ginkgo",
    "elderberry",
    "sambucus",
    "valerian",
    "milk thistle",
    "silymarin",
    "rhodiola",
    "maca",
    "saw palmetto",
    "bacopa",
    "st. john",
    "astragalus",
    "chamomile",
    "ginger",
    "garlic",
    "green tea",
    "passionflower",
    "lemon balm",
)

# Normalized (b)(2) nutrient names to reject if embedded inside a Proprietary Blend (§101.36(c)(1))
_B2_FORBIDDEN_IN_BLEND: frozenset[str] = frozenset(
    {
        "vitamin a",
        "vitamin c",
        "ascorbic acid",
        "vitamin d",
        "cholecalciferol",
        "ergocalciferol",
        "vitamin e",
        "vitamin k",
        "thiamin",
        "vitamin b1",
        "riboflavin",
        "vitamin b2",
        "niacin",
        "vitamin b3",
        "vitamin b6",
        "folate",
        "folic acid",
        "vitamin b12",
        "biotin",
        "pantothenic acid",
        "choline",
        "calcium",
        "iron",
        "phosphorus",
        "iodine",
        "magnesium",
        "zinc",
        "selenium",
        "copper",
        "manganese",
        "chromium",
        "molybdenum",
        "chloride",
        "sodium",
        "potassium",
        "protein",
        "dietary fiber",
    }
)

_WEIGHT_TO_MG: dict[str, Decimal] = {
    "mcg": Decimal("0.001"),
    "ug": Decimal("0.001"),
    "mg": Decimal("1"),
    "g": Decimal("1000"),
}


def _norm_key(raw: str) -> str:
    return " ".join(raw.strip().lower().replace("_", " ").split())


def _is_botanical(name: str, explicit_flag: bool | None) -> bool:
    if explicit_flag is not None:
        return bool(explicit_flag)
    lower = name.lower()
    return any(kw in lower for kw in _BOTANICAL_KEYWORDS)


def _format_supplement_dv(raw_amount: Decimal, dv_ref: Decimal) -> tuple[int | str, int]:
    """Return (§101.36(b)(2)(iii)(C) %DV display ('<1%' or whole '%'), whole_int)."""
    raw_pct = (raw_amount / dv_ref) * Decimal("100")
    whole = int(raw_pct.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if whole == 0:
        return "<1%", 0
    return f"{whole}%", whole


def _order_index(key: str) -> int:
    try:
        return SUPPLEMENT_VITAMIN_MINERAL_ORDER.index(key)
    except ValueError:
        return len(SUPPLEMENT_VITAMIN_MINERAL_ORDER)


def evaluate_supplement_facts(
    *,
    serving_size: str = "1 Serving",
    b2_nutrients: dict[str, Number] | None = None,
    declared_b2_order: list[str] | None = None,
    vitamin_d_unit: str = "mcg",
    other_ingredients: list[dict[str, Any]] | None = None,
    proprietary_blends: list[dict[str, Any]] | None = None,
    source_weights_check: list[dict[str, Any]] | None = None,
    group: str = "adults_4plus",
) -> dict[str, Any]:
    """Deterministically evaluate a Supplement Facts panel against 21 CFR §101.36."""
    drv_table = DRVS.get(group)
    rdi_table = RDIS.get(group)
    if drv_table is None or rdi_table is None:
        raise ValueError(f"Unknown population group: {group}")

    nutrients = b2_nutrients or {}
    declared_b2: list[dict[str, Any]] = []
    omitted_zero_b2: list[str] = []
    issues: list[str] = []

    # 1. Macros + Sodium/Potassium/Chloride under (b)(2)(i) zero-suppression & §101.36(b)(2)(iii)(C)
    for key, (rounder, unit) in _MACRO_ROUNDERS.items():
        if key not in nutrients:
            continue
        raw_val = to_decimal(nutrients[key])
        if raw_val < 0:
            raise ValueError(f"Nutrient '{key}' cannot be negative")
        rounded = rounder(raw_val)
        if rounded == 0:
            omitted_zero_b2.append(key)
            continue

        drv_key = _DRV_KEY_MAP.get(key)
        dv_display: int | str | None = None
        dv_pct_int: int | None = None
        if drv_key and drv_key in drv_table:
            dv_display, dv_pct_int = _format_supplement_dv(raw_val, drv_table[drv_key])

        declared_b2.append(
            {
                "key": key,
                "amount_declared": rounded,
                "unit": unit,
                "dv_display": dv_display,
                "dv_pct_int": dv_pct_int,
                "order_rank": -1 if key != "sodium_mg" else _order_index("sodium_mg"),
            }
        )

    # 2. Vitamins & Minerals with RDIs (§101.36(b)(2)(i) & (iii)(C): <2% omitted; >=2% nearest 1%!)
    for key in SUPPLEMENT_VITAMIN_MINERAL_ORDER:
        if key not in nutrients or key == "sodium_mg":
            continue
        raw_val = to_decimal(nutrients[key])
        if raw_val < 0:
            raise ValueError(f"Nutrient '{key}' cannot be negative")

        if key == "fluoride_mg":
            rounded_f = round_fluoride(raw_val)
            if rounded_f == 0:
                omitted_zero_b2.append(key)
                continue
            declared_b2.append(
                {
                    "key": key,
                    "amount_declared": rounded_f,
                    "unit": "mg",
                    "dv_display": "*",
                    "dv_pct_int": None,
                    "order_rank": _order_index(key),
                }
            )
            continue

        if key not in rdi_table:
            continue
        rdi = rdi_table[key]
        raw_pct = (raw_val / rdi) * Decimal("100")
        if raw_pct < Decimal("2"):
            omitted_zero_b2.append(key)
            continue

        whole_pct = int(raw_pct.quantize(Decimal("1"), rounding=ROUND_HALF_UP))
        unit = "mcg" if key.endswith("_mcg") else "mg"
        declared_b2.append(
            {
                "key": key,
                "amount_declared": _clean_number(raw_val),
                "unit": unit,
                "dv_display": f"{whole_pct}%",
                "dv_pct_int": whole_pct,
                "order_rank": _order_index(key),
            }
        )

    # Sort vitamins/minerals into mandatory §101.36(b)(2)(i)(B) left-column order
    declared_b2.sort(key=lambda item: item["order_rank"])

    # Validate caller-supplied label order if provided
    if declared_b2_order:
        ranks = [_order_index(k) for k in declared_b2_order if k in SUPPLEMENT_VITAMIN_MINERAL_ORDER]
        if ranks != sorted(ranks):
            issues.append(
                "Left-column (b)(2) vitamin/mineral order violates 21 CFR §101.36(b)(2)(i)(B) "
                "(e.g., calcium/iron must follow choline; sodium/potassium must follow chloride)."
            )

    # Vitamin D must be declared in mcg (optional IU only in parentheses)
    if "vitamin_d_mcg" in nutrients and vitamin_d_unit.strip().lower() in ("iu", "iu_only"):
        issues.append(
            "Vitamin D must be declared in micrograms (mcg); IU may only appear in parentheses after mcg (21 CFR §101.36(b)(2)(ii)(B))."
        )

    # Elemental weight vs. source salt weight check
    for sw in source_weights_check or []:
        basis = str(sw.get("declared_basis", "")).strip().lower()
        if basis in ("salt", "compound", "source", "source_compound"):
            ing_name = sw.get("ingredient", "dietary ingredient")
            src_comp = sw.get("source_compound", "source compound")
            issues.append(
                f"Quantitative weight for '{ing_name}' must reflect the elemental dietary ingredient rather than the '{src_comp}' source weight (21 CFR §101.36(b)(2)(ii))."
            )

    # 3. Other dietary ingredients (b)(3) + botanical plant-part requirement (§101.4(h) & §101.36(d))
    declared_b3: list[dict[str, Any]] = []
    for item in other_ingredients or []:
        name = str(item["name"]).strip()
        is_bot = _is_botanical(name, item.get("is_botanical"))
        plant_part = str(item.get("plant_part", "")).strip()
        if is_bot and not plant_part:
            issues.append(
                f"Botanical dietary ingredient '{name}' must specify the part of the plant (e.g., root, leaf, seed) under 21 CFR §101.4(h) & §101.36(d)(1)."
            )
        declared_b3.append(
            {
                "name": name,
                "amount": item.get("amount"),
                "unit": item.get("unit", "mg"),
                "is_botanical": is_bot,
                "plant_part": plant_part or None,
                "dv_display": "Daily Value not established (*)",
            }
        )

    # 4. Proprietary Blends (§101.36(c))
    blend_reports: list[dict[str, Any]] = []
    for blend in proprietary_blends or []:
        blend_name = str(blend.get("name", "Proprietary Blend")).strip()
        components = blend.get("ingredients", [])
        component_weights_mg: list[Decimal] = []

        for comp in components:
            cname = str(comp["name"]).strip()
            norm_cname = _norm_key(cname)
            if any(b2 == norm_cname or norm_cname.startswith(b2 + " ") for b2 in _B2_FORBIDDEN_IN_BLEND):
                issues.append(
                    f"(b)(2)-dietary ingredient '{cname}' cannot be grouped inside '{blend_name}'; declare separately with %DV (21 CFR §101.36(c)(1))."
                )
            if _is_botanical(cname, comp.get("is_botanical")) and not str(comp.get("plant_part", "")).strip():
                issues.append(
                    f"Botanical '{cname}' inside '{blend_name}' must state the plant part under 21 CFR §101.4(h) & §101.36(d)(1)."
                )
            amt = comp.get("amount_mg")
            if amt is not None:
                unit = str(comp.get("unit", "mg")).strip().lower()
                scale = _WEIGHT_TO_MG.get(unit)
                if scale is None:
                    raise ValueError(f"Unsupported weight unit {unit!r} in proprietary blend '{blend_name}'")
                component_weights_mg.append(to_decimal(amt) * scale)

        if len(component_weights_mg) > 1 and any(
            component_weights_mg[i] < component_weights_mg[i + 1] for i in range(len(component_weights_mg) - 1)
        ):
            issues.append(
                f"Ingredients in '{blend_name}' must be listed in descending order of predominance by weight (21 CFR §101.36(c)(2))."
            )

        declared_total = blend.get("declared_total_mg")
        computed_total = sum(component_weights_mg, Decimal("0"))
        if declared_total is not None and component_weights_mg:
            d_tot = to_decimal(declared_total)
            if abs(d_tot - computed_total) > Decimal("0.01"):
                issues.append(
                    f"Proprietary blend '{blend_name}' declared total ({_clean_number(d_tot)} mg) does not equal component sum ({_clean_number(computed_total)} mg) (21 CFR §101.36(c)(3))."
                )

        blend_reports.append(
            {
                "name": blend_name,
                "declared_total_mg": declared_total if declared_total is not None else _clean_number(computed_total),
                "computed_total_mg": _clean_number(computed_total),
                "components_count": len(components),
                "dv_display": "* (Daily Value not established)",
            }
        )

    compliant = len(issues) == 0
    return {
        "compliant": compliant,
        "status": "compliant" if compliant else "supplement_facts_non_compliant",
        "serving_size": serving_size,
        "population_group": group,
        "declared_b2_ingredients": declared_b2,
        "omitted_zero_b2_ingredients": omitted_zero_b2,
        "other_dietary_ingredients": declared_b3,
        "proprietary_blends": blend_reports,
        "issues": issues,
        "rule": "21 CFR 101.36 (Supplement Facts) & 21 CFR 101.4(h)",
    }
