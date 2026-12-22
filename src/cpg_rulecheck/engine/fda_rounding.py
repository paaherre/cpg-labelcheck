"""Deterministic FDA 21 CFR §101.9 nutrition rounding, %DV, and Atwater math."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from typing import Any

Number = int | float | str | Decimal

# 21 CFR §101.9(c)(9) Daily Reference Values (DRVs) by population group
DRVS: dict[str, dict[str, Decimal]] = {
    "adults_4plus": {
        "total_fat_g": Decimal("78"),
        "saturated_fat_g": Decimal("20"),
        "cholesterol_mg": Decimal("300"),
        "total_carbohydrate_g": Decimal("275"),
        "sodium_mg": Decimal("2300"),
        "dietary_fiber_g": Decimal("28"),
        "protein_g": Decimal("50"),
        "added_sugars_g": Decimal("50"),
    },
    "infants": {
        "total_fat_g": Decimal("30"),
        "total_carbohydrate_g": Decimal("95"),
    },
    "children_1_3": {
        "total_fat_g": Decimal("39"),
        "saturated_fat_g": Decimal("10"),
        "cholesterol_mg": Decimal("300"),
        "total_carbohydrate_g": Decimal("150"),
        "sodium_mg": Decimal("1500"),
        "dietary_fiber_g": Decimal("14"),
        "protein_g": Decimal("13"),
        "added_sugars_g": Decimal("25"),
    },
    "pregnant_lactating": {
        "total_fat_g": Decimal("78"),
        "saturated_fat_g": Decimal("20"),
        "cholesterol_mg": Decimal("300"),
        "total_carbohydrate_g": Decimal("275"),
        "sodium_mg": Decimal("2300"),
        "dietary_fiber_g": Decimal("28"),
        "added_sugars_g": Decimal("50"),
    },
}

# 21 CFR §101.9(c)(8)(iv) Reference Daily Intakes (RDIs)
RDIS: dict[str, dict[str, Decimal]] = {
    "adults_4plus": {
        "vitamin_d_mcg": Decimal("20"),
        "calcium_mg": Decimal("1300"),
        "iron_mg": Decimal("18"),
        "potassium_mg": Decimal("4700"),
        "vitamin_a_mcg": Decimal("900"),
        "vitamin_c_mg": Decimal("90"),
        "vitamin_e_mg": Decimal("15"),
        "vitamin_k_mcg": Decimal("120"),
        "thiamin_mg": Decimal("1.2"),
        "riboflavin_mg": Decimal("1.3"),
        "niacin_mg": Decimal("16"),
        "vitamin_b6_mg": Decimal("1.7"),
        "folate_mcg": Decimal("400"),
        "vitamin_b12_mcg": Decimal("2.4"),
        "biotin_mcg": Decimal("30"),
        "pantothenic_acid_mg": Decimal("5"),
        "phosphorus_mg": Decimal("1250"),
        "iodine_mcg": Decimal("150"),
        "magnesium_mg": Decimal("420"),
        "zinc_mg": Decimal("11"),
        "selenium_mcg": Decimal("55"),
        "copper_mg": Decimal("0.9"),
        "manganese_mg": Decimal("2.3"),
        "chromium_mcg": Decimal("35"),
        "molybdenum_mcg": Decimal("45"),
        "chloride_mg": Decimal("2300"),
        "choline_mg": Decimal("550"),
    },
    "infants": {
        "vitamin_d_mcg": Decimal("10"),
        "calcium_mg": Decimal("260"),
        "iron_mg": Decimal("11"),
        "potassium_mg": Decimal("700"),
        "protein_g": Decimal("11"),
    },
    "children_1_3": {
        "vitamin_d_mcg": Decimal("15"),
        "calcium_mg": Decimal("700"),
        "iron_mg": Decimal("7"),
        "potassium_mg": Decimal("3000"),
    },
    "pregnant_lactating": {
        "vitamin_d_mcg": Decimal("15"),
        "calcium_mg": Decimal("1300"),
        "iron_mg": Decimal("27"),
        "potassium_mg": Decimal("5100"),
        "protein_g": Decimal("71"),
    },
}

# 21 CFR §101.9(c)(1)(i)(F) caloric factors for sugar alcohols (kcal/g)
SUGAR_ALCOHOL_KCAL_PER_G: dict[str, Decimal] = {
    "isomalt": Decimal("2.0"),
    "lactitol": Decimal("2.0"),
    "xylitol": Decimal("2.4"),
    "maltitol": Decimal("2.1"),
    "sorbitol": Decimal("2.6"),
    "hydrogenated_starch_hydrolysates": Decimal("3.0"),
    "hsh": Decimal("3.0"),
    "mannitol": Decimal("1.6"),
    "erythritol": Decimal("0.0"),
}


def to_decimal(value: Number) -> Decimal:
    """Convert numeric input via string representation to prevent binary float drift."""
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def round_half_up_increment(value: Number, increment: Number) -> Decimal:
    """Round value to nearest increment using arithmetic half-up rounding."""
    d_val = to_decimal(value)
    d_inc = to_decimal(increment)
    if d_inc <= 0:
        raise ValueError(f"Increment must be positive, got {increment}")
    return (d_val / d_inc).quantize(Decimal("1"), rounding=ROUND_HALF_UP) * d_inc


def _clean_number(d: Decimal) -> int | float:
    """Convert Decimal to int when exact whole number, otherwise float."""
    normalized = d.normalize()
    if normalized == normalized.to_integral_value():
        return int(normalized)
    return float(d)


def round_calories(kcal: Number) -> int:
    """Round calories per 21 CFR §101.9(c)(1): <5 -> 0, <=50 -> nearest 5, >50 -> nearest 10."""
    d = to_decimal(kcal)
    if d < 0:
        raise ValueError("Calories cannot be negative")
    if d < Decimal("5"):
        return 0
    if d <= Decimal("50"):
        return int(round_half_up_increment(d, 5))
    return int(round_half_up_increment(d, 10))


def round_fat(grams: Number) -> int | float:
    """Round fat/fatty acids per 21 CFR §101.9(c)(2): <0.5 -> 0, <5 -> nearest 0.5, >=5 -> nearest 1."""
    d = to_decimal(grams)
    if d < 0:
        raise ValueError("Fat grams cannot be negative")
    if d < Decimal("0.5"):
        return 0
    if d < Decimal("5"):
        return _clean_number(round_half_up_increment(d, "0.5"))
    return int(round_half_up_increment(d, 1))


def round_cholesterol(mg: Number) -> int | str:
    """Round cholesterol per 21 CFR §101.9(c)(3): <2 -> 0, 2..<5 -> '<5 mg', >=5 -> nearest 5."""
    d = to_decimal(mg)
    if d < 0:
        raise ValueError("Cholesterol mg cannot be negative")
    if d < Decimal("2"):
        return 0
    if d < Decimal("5"):
        return "<5 mg"
    return int(round_half_up_increment(d, 5))


def round_sodium(mg: Number) -> int:
    """Round sodium per 21 CFR §101.9(c)(4): <5 -> 0, 5..140 -> nearest 5, >140 -> nearest 10."""
    d = to_decimal(mg)
    if d < 0:
        raise ValueError("Sodium mg cannot be negative")
    if d < Decimal("5"):
        return 0
    if d <= Decimal("140"):
        return int(round_half_up_increment(d, 5))
    return int(round_half_up_increment(d, 10))


def round_fluoride(mg: Number) -> int | float:
    """Round fluoride per 21 CFR §101.9(c)(5): <0.1 -> 0, <=0.8 -> nearest 0.1, >0.8 -> nearest 0.2."""
    d = to_decimal(mg)
    if d < 0:
        raise ValueError("Fluoride mg cannot be negative")
    if d < Decimal("0.1"):
        return 0
    if d <= Decimal("0.8"):
        return _clean_number(round_half_up_increment(d, "0.1"))
    return _clean_number(round_half_up_increment(d, "0.2"))


def round_gram_macro(grams: Number) -> int | str:
    """Round carb/fiber/sugars/protein per 21 CFR §101.9(c)(6)-(7): <0.5 -> 0, <1 -> '<1 g', >=1 -> nearest 1."""
    d = to_decimal(grams)
    if d < 0:
        raise ValueError("Nutrient grams cannot be negative")
    if d < Decimal("0.5"):
        return 0
    if d < Decimal("1"):
        return "<1 g"
    return int(round_half_up_increment(d, 1))


def compute_drv_dv_pct(
    nutrient_key: str,
    amount: Number | str,
    *,
    group: str = "adults_4plus",
    actual_amount: Number | None = None,
) -> int:
    """Compute %DV for a DRV food component rounded to nearest whole percent per §101.9(d)(7)(ii)."""
    drv_table = DRVS.get(group)
    if drv_table is None:
        raise ValueError(f"Unknown population group: {group}")
    drv = drv_table.get(nutrient_key)
    if drv is None:
        raise ValueError(f"No DRV defined for {nutrient_key} in group {group}")

    if isinstance(amount, str):
        # For "<1 g" or "<5 mg", use actual unrounded amount if supplied, else numeric bound
        if actual_amount is not None:
            num = to_decimal(actual_amount)
        elif amount == "<1 g":
            num = Decimal("1")
        elif amount == "<5 mg":
            num = Decimal("5")
        else:
            raise ValueError(f"Unsupported string nutrient declaration: {amount}")
    else:
        num = to_decimal(amount)

    if num == 0:
        return 0
    pct = (num / drv) * Decimal("100")
    return int(pct.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def round_vitamin_mineral_dv_pct(pct: Number) -> int:
    """Round vitamin/mineral %DV per 21 CFR §101.9(c)(8)(iii): <2 -> 0, <=10 -> 2%, <=50 -> 5%, >50 -> 10%."""
    d = to_decimal(pct)
    if d < 0:
        raise ValueError("Percent DV cannot be negative")
    if d < Decimal("2"):
        return 0
    if d <= Decimal("10"):
        return int(round_half_up_increment(d, 2))
    if d <= Decimal("50"):
        return int(round_half_up_increment(d, 5))
    return int(round_half_up_increment(d, 10))


def compute_rdi_dv_pct(
    nutrient_key: str,
    amount: Number,
    *,
    group: str = "adults_4plus",
) -> int:
    """Compute and round vitamin/mineral %DV against 21 CFR §101.9(c)(8)(iv) RDIs."""
    rdi_table = RDIS.get(group)
    if rdi_table is None:
        raise ValueError(f"Unknown population group: {group}")
    rdi = rdi_table.get(nutrient_key)
    if rdi is None:
        raise ValueError(f"No RDI defined for {nutrient_key} in group {group}")
    raw_pct = (to_decimal(amount) / rdi) * Decimal("100")
    return round_vitamin_mineral_dv_pct(raw_pct)


def compute_atwater_calories(
    *,
    protein_g: Number = 0,
    total_fat_g: Number = 0,
    total_carbohydrate_g: Number = 0,
    soluble_nondigestible_carb_g: Number = 0,
    insoluble_nondigestible_carb_g: Number = 0,
    sugar_alcohols_g: dict[str, Number] | None = None,
) -> dict[str, Any]:
    """Calculate raw and declared calories using 21 CFR §101.9(c)(1)(i)(C) & (F)."""
    p = to_decimal(protein_g)
    f = to_decimal(total_fat_g)
    c = to_decimal(total_carbohydrate_g)
    sol_nd = to_decimal(soluble_nondigestible_carb_g)
    insol_nd = to_decimal(insoluble_nondigestible_carb_g)

    sa_total = Decimal("0")
    sa_kcal = Decimal("0")
    for name, qty in (sugar_alcohols_g or {}).items():
        key = name.strip().lower().replace(" ", "_")
        if key not in SUGAR_ALCOHOL_KCAL_PER_G:
            raise ValueError(f"Unsupported sugar alcohol '{name}' in §101.9(c)(1)(i)(F)")
        d_qty = to_decimal(qty)
        sa_total += d_qty
        sa_kcal += d_qty * SUGAR_ALCOHOL_KCAL_PER_G[key]

    digestible_carb = c - sol_nd - insol_nd - sa_total
    if digestible_carb < 0:
        raise ValueError("Non-digestible carbs + sugar alcohols exceed total carbohydrate")

    raw_kcal = p * Decimal("4") + f * Decimal("9") + digestible_carb * Decimal("4") + sol_nd * Decimal("2") + sa_kcal
    return {
        "calories_raw": float(raw_kcal),
        "calories_declared": round_calories(raw_kcal),
    }


def evaluate_simplified_format(nutrients_per_serving: dict[str, Number]) -> dict[str, Any]:
    """Determine §101.9(f) simplified format eligibility (>=8 of 15 core nutrients insignificant)."""
    # Map canonical keys to rounding check for insignificance (0 or '<1 g')
    checkers: dict[str, Any] = {
        "calories": lambda v: round_calories(v) == 0,
        "total_fat_g": lambda v: round_fat(v) == 0,
        "saturated_fat_g": lambda v: round_fat(v) == 0,
        "trans_fat_g": lambda v: round_fat(v) == 0,
        "cholesterol_mg": lambda v: round_cholesterol(v) == 0,
        "sodium_mg": lambda v: round_sodium(v) == 0,
        "total_carbohydrate_g": lambda v: round_gram_macro(v) in (0, "<1 g"),
        "dietary_fiber_g": lambda v: round_gram_macro(v) in (0, "<1 g"),
        "total_sugars_g": lambda v: round_gram_macro(v) == 0,
        "added_sugars_g": lambda v: round_gram_macro(v) == 0,
        "protein_g": lambda v: round_gram_macro(v) in (0, "<1 g"),
        "vitamin_d_mcg": lambda v: compute_rdi_dv_pct("vitamin_d_mcg", v) == 0,
        "calcium_mg": lambda v: compute_rdi_dv_pct("calcium_mg", v) == 0,
        "iron_mg": lambda v: compute_rdi_dv_pct("iron_mg", v) == 0,
        "potassium_mg": lambda v: compute_rdi_dv_pct("potassium_mg", v) == 0,
    }
    insignificant: list[str] = []
    for key, fn in checkers.items():
        val = nutrients_per_serving.get(key, 0)
        if fn(val):
            insignificant.append(key)

    return {
        "insignificant_count": len(insignificant),
        "insignificant_nutrients": insignificant,
        "simplified_format_eligible": len(insignificant) >= 8,
    }


def compute_nutrition_facts(
    raw_per_serving: dict[str, Number],
    *,
    group: str = "adults_4plus",
    dv_basis: str = "declared",
) -> dict[str, Any]:
    """Build complete FDA 21 CFR §101.9 rounded Nutrition Facts payload from raw amounts."""
    cal_raw = raw_per_serving.get("calories", 0)
    fat_raw = raw_per_serving.get("total_fat_g", 0)
    sat_raw = raw_per_serving.get("saturated_fat_g", 0)
    trans_raw = raw_per_serving.get("trans_fat_g", 0)
    chol_raw = raw_per_serving.get("cholesterol_mg", 0)
    sod_raw = raw_per_serving.get("sodium_mg", 0)
    carb_raw = raw_per_serving.get("total_carbohydrate_g", 0)
    fiber_raw = raw_per_serving.get("dietary_fiber_g", 0)
    sugars_raw = raw_per_serving.get("total_sugars_g", 0)
    added_sugars_raw = raw_per_serving.get("added_sugars_g", 0)
    protein_raw = raw_per_serving.get("protein_g", 0)

    vit_d_raw = raw_per_serving.get("vitamin_d_mcg", 0)
    calcium_raw = raw_per_serving.get("calcium_mg", 0)
    iron_raw = raw_per_serving.get("iron_mg", 0)
    potassium_raw = raw_per_serving.get("potassium_mg", 0)

    calories_declared = round_calories(cal_raw)
    total_fat_g = round_fat(fat_raw)
    saturated_fat_g = round_fat(sat_raw)
    trans_fat_g = round_fat(trans_raw)
    cholesterol_mg = round_cholesterol(chol_raw)
    sodium_mg = round_sodium(sod_raw)
    total_carbohydrate_g = round_gram_macro(carb_raw)
    dietary_fiber_g = round_gram_macro(fiber_raw)
    total_sugars_g = round_gram_macro(sugars_raw)
    added_sugars_g = round_gram_macro(added_sugars_raw)
    protein_g = round_gram_macro(protein_raw)

    def _dv_input(declared_val: int | float | str, actual_val: Number) -> Number | str:
        return actual_val if dv_basis == "actual" else declared_val

    result: dict[str, Any] = {
        "calories_declared": calories_declared,
        "total_fat_g": total_fat_g,
        "saturated_fat_g": saturated_fat_g,
        "trans_fat_g": trans_fat_g,
        "cholesterol_mg": cholesterol_mg,
        "sodium_mg": sodium_mg,
        "total_carbohydrate_g": total_carbohydrate_g,
        "dietary_fiber_g": dietary_fiber_g,
        "total_sugars_g": total_sugars_g,
        "added_sugars_g": added_sugars_g,
        "protein_g": protein_g,
        "total_fat_dv_pct": compute_drv_dv_pct("total_fat_g", _dv_input(total_fat_g, fat_raw), group=group, actual_amount=fat_raw),
        "saturated_fat_dv_pct": compute_drv_dv_pct("saturated_fat_g", _dv_input(saturated_fat_g, sat_raw), group=group, actual_amount=sat_raw),
        "cholesterol_dv_pct": compute_drv_dv_pct("cholesterol_mg", _dv_input(cholesterol_mg, chol_raw), group=group, actual_amount=chol_raw),
        "sodium_dv_pct": compute_drv_dv_pct("sodium_mg", _dv_input(sodium_mg, sod_raw), group=group, actual_amount=sod_raw),
        "total_carbohydrate_dv_pct": compute_drv_dv_pct("total_carbohydrate_g", _dv_input(total_carbohydrate_g, carb_raw), group=group, actual_amount=carb_raw),
        "dietary_fiber_dv_pct": compute_drv_dv_pct("dietary_fiber_g", _dv_input(dietary_fiber_g, fiber_raw), group=group, actual_amount=fiber_raw),
        "added_sugars_dv_pct": compute_drv_dv_pct("added_sugars_g", _dv_input(added_sugars_g, added_sugars_raw), group=group, actual_amount=added_sugars_raw),
        "vitamin_d_mcg": _clean_number(to_decimal(vit_d_raw).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if to_decimal(vit_d_raw) > 0
        else 0,
        "vitamin_d_dv_pct": compute_rdi_dv_pct("vitamin_d_mcg", vit_d_raw, group=group),
        "calcium_mg": int(round_half_up_increment(calcium_raw, 1)),
        "calcium_dv_pct": compute_rdi_dv_pct("calcium_mg", calcium_raw, group=group),
        "iron_mg": _clean_number(to_decimal(iron_raw).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP))
        if to_decimal(iron_raw) > 0
        else 0,
        "iron_dv_pct": compute_rdi_dv_pct("iron_mg", iron_raw, group=group),
        "potassium_mg": int(round_half_up_increment(potassium_raw, 1)),
        "potassium_dv_pct": compute_rdi_dv_pct("potassium_mg", potassium_raw, group=group),
    }
    return result
