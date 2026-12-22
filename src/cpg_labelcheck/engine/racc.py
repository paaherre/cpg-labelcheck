"""Deterministic 21 CFR §101.12 RACC lookup, §101.9(b) serving rules, and nutrient content claims."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from cpg_labelcheck.engine.fda_rounding import (
    DRVS,
    Number,
    RDIS,
    _clean_number,
    round_half_up_increment,
    to_decimal,
)

# 21 CFR §101.9(b)(5)(viii) standardized metric equivalents
FDA_HOUSEHOLD_TO_METRIC: dict[str, Decimal] = {
    "tsp_ml": Decimal("5"),
    "tbsp_ml": Decimal("15"),
    "cup_ml": Decimal("240"),
    "fl_oz_ml": Decimal("30"),
    "oz_g": Decimal("28"),
}

# Representative 21 CFR §101.12(b) Table 2 Reference Amounts Customarily Consumed (RACC)
RACC_CATALOG: dict[str, dict[str, Any]] = {
    "ice_cream": {
        "category": "Ice cream, frozen yogurt, sherbet, frozen novelties",
        "racc_value": Decimal("0.6667"),
        "racc_unit": "cups",
        "racc_cups": 0.6667,
        "racc_ml": 160,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "beverage_carbonated": {
        "category": "Carbonated and noncarbonated beverages, wine coolers, water",
        "racc_value": Decimal("360"),
        "racc_unit": "mL",
        "racc_ml": 360,
        "racc_fl_oz": 12,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "milk": {
        "category": "Milk, milk-substitute beverages, milk-based drinks",
        "racc_value": Decimal("240"),
        "racc_unit": "mL",
        "racc_ml": 240,
        "racc_cups": 1,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "yogurt": {
        "category": "Yogurt",
        "racc_value": Decimal("170"),
        "racc_unit": "g",
        "racc_g": 170,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "cheese_general": {
        "category": "Cheese, all others (including cheddar, cream cheese)",
        "racc_value": Decimal("30"),
        "racc_unit": "g",
        "racc_g": 30,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "cheese_grated_hard": {
        "category": "Cheese, grated hard (e.g., Parmesan, Romano)",
        "racc_value": Decimal("5"),
        "racc_unit": "g",
        "racc_g": 5,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "bakery_muffins": {
        "category": "Bagels, toaster pastries, muffins (excluding English muffins)",
        "racc_value": Decimal("110"),
        "racc_unit": "g",
        "racc_g": 110,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "bakery_bread": {
        "category": "Breads (excluding sweet quick type), rolls",
        "racc_value": Decimal("50"),
        "racc_unit": "g",
        "racc_g": 50,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "cookies": {
        "category": "Cookies",
        "racc_value": Decimal("30"),
        "racc_unit": "g",
        "racc_g": 30,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "snacks_chips": {
        "category": "Snacks (chips, pretzels, popcorn, snack mixes)",
        "racc_value": Decimal("30"),
        "racc_unit": "g",
        "racc_g": 30,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "cereal_hot_dry_plain": {
        "category": "Breakfast cereals (hot cereal type), plain dry cereal",
        "racc_value": Decimal("40"),
        "racc_unit": "g",
        "racc_g": 40,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "cereal_rte_medium": {
        "category": "Breakfast cereals, ready-to-eat (20 g to <43 g per cup)",
        "racc_value": Decimal("40"),
        "racc_unit": "g",
        "racc_g": 40,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
    "nuts_seeds": {
        "category": "Nuts, seeds and mixtures, all types",
        "racc_value": Decimal("30"),
        "racc_unit": "g",
        "racc_g": 30,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "nut_butter": {
        "category": "Nut and seed butters, pastes, or creams",
        "racc_value": Decimal("32"),
        "racc_unit": "g",
        "racc_tbsp": 2,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "salad_dressing": {
        "category": "Dressings for salads",
        "racc_value": Decimal("30"),
        "racc_unit": "g",
        "racc_g": 30,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "dips_hummus": {
        "category": "All dips (e.g., bean dips, dairy-based dips, salsa)",
        "racc_value": Decimal("30"),
        "racc_unit": "mL",
        "racc_tbsp": 2,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "condiment_minor": {
        "category": "Minor condiments (horseradish, hot sauces, mustards)",
        "racc_value": Decimal("5"),
        "racc_unit": "mL",
        "racc_tsp": 1,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "butter_oil": {
        "category": "Butter, margarine, oil, shortening",
        "racc_value": Decimal("15"),
        "racc_unit": "mL",
        "racc_tbsp": 1,
        "is_small_racc": True,
        "rule": "21 CFR 101.12(b)",
    },
    "grain_bars": {
        "category": "Grain-based bars with or without filling or coating",
        "racc_value": Decimal("40"),
        "racc_unit": "g",
        "racc_g": 40,
        "is_small_racc": False,
        "rule": "21 CFR 101.12(b)",
    },
}


def get_racc_entry(category_key: str) -> dict[str, Any]:
    """Retrieve a RACC entry from the §101.12(b) catalog."""
    entry = RACC_CATALOG.get(category_key)
    if entry is None:
        raise ValueError(f"Unknown RACC category key: {category_key}")
    return entry


def round_servings_per_container(raw_servings: Number) -> int | float:
    """Round servings per container per 21 CFR §101.9(b)(8)(i)."""
    d = to_decimal(raw_servings)
    if d <= 0:
        raise ValueError("Servings per container must be positive")
    if d < Decimal("2"):
        return int(round_half_up_increment(d, 1))
    if d <= Decimal("5"):
        return _clean_number(round_half_up_increment(d, "0.5"))
    return int(round_half_up_increment(d, 1))


def analyze_container_serving(
    *,
    category_key: str | None = None,
    racc_value: Number | None = None,
    package_total: Number,
    is_individually_packaged: bool = True,
    is_exempt_small_or_tabular: bool = False,
) -> dict[str, Any]:
    """Compute servings per container, single-serving vs dual-column status per §101.9(b)(6) & (12)."""
    entry = get_racc_entry(category_key) if category_key else {}
    racc_dec = to_decimal(racc_value if racc_value is not None else entry["racc_value"])
    pkg_dec = to_decimal(package_total)
    if racc_dec <= 0 or pkg_dec <= 0:
        raise ValueError("RACC and package_total must be positive")

    # Treat 2/3 cup fractional RACC exactly when cups match 0.6667
    if racc_dec == Decimal("0.6667"):
        ratio = pkg_dec / (Decimal("2") / Decimal("3"))
    else:
        ratio = pkg_dec / racc_dec
    pct_of_racc = ratio * Decimal("100")

    if is_individually_packaged and pct_of_racc < Decimal("200"):
        result: dict[str, Any] = {
            "pct_of_racc": float(pct_of_racc.quantize(Decimal("0.01"))),
            "is_single_serving": True,
            "servings_per_container": 1,
            "dual_column_required": False,
            "dual_column_voluntary": pct_of_racc > Decimal("150"),
            "rule": "21 CFR 101.12(b) & 101.9(b)(6)",
        }
    else:
        servings = round_servings_per_container(ratio)
        dual_req = (
            is_individually_packaged
            and Decimal("200") <= pct_of_racc <= Decimal("300")
            and not is_exempt_small_or_tabular
        )
        result = {
            "pct_of_racc": float(pct_of_racc.quantize(Decimal("0.01"))),
            "is_single_serving": False,
            "servings_per_container": servings,
            "dual_column_required": dual_req,
            "dual_column_voluntary": False,
            "rule": "21 CFR 101.12(b) & 101.9(b)(12)" if dual_req else "21 CFR 101.12(b) & 101.9(b)(8)",
        }

    if "racc_cups" in entry:
        result["racc_cups"] = entry["racc_cups"]
    if "racc_ml" in entry:
        result["racc_ml"] = entry["racc_ml"]
    if "racc_g" in entry:
        result["racc_g"] = entry["racc_g"]
    return result


def analyze_discrete_unit_serving(
    *,
    unit_weight_g: Number,
    racc_g: Number,
) -> dict[str, Any]:
    """Determine discrete unit serving rules per 21 CFR §101.9(b)(2)(i)."""
    unit_dec = to_decimal(unit_weight_g)
    racc_dec = to_decimal(racc_g)
    if unit_dec <= 0 or racc_dec <= 0:
        raise ValueError("unit_weight_g and racc_g must be positive")

    unit_pct = (unit_dec / racc_dec) * Decimal("100")

    if unit_pct <= Decimal("50"):
        units = max(1, int(round_half_up_increment(racc_dec / unit_dec, 1)))
        return {
            "unit_pct_of_racc": float(unit_pct.quantize(Decimal("0.01"))),
            "allowed_unit_counts": [units],
            "serving_units": units,
            "dual_column_required": False,
            "rule": "21 CFR 101.9(b)(2)(i)(A)",
        }
    if unit_pct < Decimal("67"):
        return {
            "unit_pct_of_racc": float(unit_pct.quantize(Decimal("0.01"))),
            "allowed_unit_counts": [1, 2],
            "dual_column_required": False,
            "rule": "21 CFR 101.9(b)(2)(i)(B)",
        }
    if unit_pct < Decimal("200"):
        return {
            "unit_pct_of_racc": float(unit_pct.quantize(Decimal("0.01"))),
            "allowed_unit_counts": [1],
            "serving_units": 1,
            "dual_column_required": False,
            "rule": "21 CFR 101.9(b)(2)(i)(C)",
        }
    if unit_pct <= Decimal("300"):
        # Fractional slice approximating RACC (e.g. 1/2 unit when 200-300%)
        denom = max(2, int(round_half_up_increment(unit_dec / racc_dec, 1)))
        return {
            "unit_pct_of_racc": float(unit_pct.quantize(Decimal("0.01"))),
            "serving_fraction": f"1/{denom}",
            "serving_grams": _clean_number((unit_dec / Decimal(denom)).quantize(Decimal("1"))),
            "dual_column_required": True,
            "dual_column_basis": "per_serving_and_per_unit",
            "rule": "21 CFR 101.9(b)(2)(i)(D)",
        }
    denom = max(3, int(round_half_up_increment(unit_dec / racc_dec, 1)))
    return {
        "unit_pct_of_racc": float(unit_pct.quantize(Decimal("0.01"))),
        "serving_fraction": f"1/{denom}",
        "dual_column_required": False,
        "rule": "21 CFR 101.9(b)(2)(ii)",
    }


def _per_50g_amount(amount_per_racc: Decimal, racc_g_or_ml: Decimal) -> Decimal:
    return (amount_per_racc / racc_g_or_ml) * Decimal("50")


def _evaluate_small_racc_threshold(
    *,
    amount_per_racc: Decimal,
    threshold: Decimal,
    racc_g_or_ml: Decimal,
    is_small_racc: bool,
) -> tuple[bool, Decimal | None]:
    per_50g = _per_50g_amount(amount_per_racc, racc_g_or_ml) if is_small_racc else None
    passed = amount_per_racc <= threshold and (per_50g is None or per_50g <= threshold)
    return passed, (float(per_50g.quantize(Decimal("0.01"))) if per_50g is not None else None)


def evaluate_nutrient_claim(
    *,
    claim: str,
    racc_g_or_ml: Number | None = None,
    is_small_racc: bool | None = None,
    is_meal_or_main_dish: bool = False,
    calories_per_racc: Number = 0,
    calories_per_serving: Number | None = None,
    total_fat_per_racc_g: Number = 0,
    total_fat_per_serving_g: Number | None = None,
    saturated_fat_per_racc_g: Number = 0,
    trans_fat_per_racc_g: Number = 0,
    cholesterol_per_racc_mg: Number = 0,
    cholesterol_per_serving_mg: Number | None = None,
    sodium_per_racc_mg: Number = 0,
    sodium_per_serving_mg: Number | None = None,
    nutrient_key: str | None = None,
    nutrient_per_racc: Number | None = None,
    gluten_ppm: Number | None = None,
    has_unprocessed_gluten_grain: bool = False,
    declares_wheat_ingredient: bool = False,
    reference_value: Number | None = None,
    product_value: Number | None = None,
) -> dict[str, Any]:
    """Evaluate nutrient content and gluten-free claims under 21 CFR §101.54, §101.60–62, §101.91."""
    key = claim.strip().lower().replace("-", "_").replace(" ", "_")
    racc_dec = to_decimal(racc_g_or_ml) if racc_g_or_ml is not None else Decimal("100")
    small_racc = is_small_racc if is_small_racc is not None else (racc_dec <= Decimal("30"))

    cal_r = to_decimal(calories_per_racc)
    cal_s = to_decimal(calories_per_serving) if calories_per_serving is not None else cal_r
    fat_r = to_decimal(total_fat_per_racc_g)
    fat_s = to_decimal(total_fat_per_serving_g) if total_fat_per_serving_g is not None else fat_r
    sat_r = to_decimal(saturated_fat_per_racc_g)
    trans_r = to_decimal(trans_fat_per_racc_g)
    chol_r = to_decimal(cholesterol_per_racc_mg)
    chol_s = to_decimal(cholesterol_per_serving_mg) if cholesterol_per_serving_mg is not None else chol_r
    sod_r = to_decimal(sodium_per_racc_mg)
    sod_s = to_decimal(sodium_per_serving_mg) if sodium_per_serving_mg is not None else sod_r

    if key in ("calorie_free", "zero_calories", "no_calories"):
        return {
            "claim": key,
            "allowed": cal_r < Decimal("5") and cal_s < Decimal("5"),
            "rule": "21 CFR 101.60(b)(1)",
        }

    if key == "low_calorie":
        if is_meal_or_main_dish:
            per_100g = (cal_r / racc_dec) * Decimal("100")
            return {
                "claim": key,
                "allowed": per_100g <= Decimal("120"),
                "per_100g": float(per_100g.quantize(Decimal("0.01"))),
                "rule": "21 CFR 101.60(b)(3)",
            }
        passed, per_50g = _evaluate_small_racc_threshold(
            amount_per_racc=cal_r,
            threshold=Decimal("40"),
            racc_g_or_ml=racc_dec,
            is_small_racc=small_racc,
        )
        return {
            "claim": key,
            "allowed": passed,
            "small_racc_50g_check": small_racc,
            "per_50g": per_50g,
            "rule": "21 CFR 101.60(b)(2)",
        }

    if key == "sodium_free":
        return {
            "claim": key,
            "allowed": sod_r < Decimal("5") and sod_s < Decimal("5"),
            "rule": "21 CFR 101.61(b)(1)",
        }

    if key in ("very_low_sodium", "low_sodium"):
        limit = Decimal("35") if key == "very_low_sodium" else Decimal("140")
        sec = "101.61(b)(2)" if key == "very_low_sodium" else "101.61(b)(4)"
        if is_meal_or_main_dish:
            per_100g = (sod_r / racc_dec) * Decimal("100")
            return {
                "claim": key,
                "allowed": per_100g <= limit,
                "per_100g": float(per_100g.quantize(Decimal("0.01"))),
                "rule": f"21 CFR {sec}",
            }
        passed, per_50g = _evaluate_small_racc_threshold(
            amount_per_racc=sod_r,
            threshold=limit,
            racc_g_or_ml=racc_dec,
            is_small_racc=small_racc,
        )
        return {
            "claim": key,
            "allowed": passed,
            "small_racc_50g_check": small_racc,
            "per_50g": per_50g,
            "rule": f"21 CFR {sec}",
        }

    if key == "fat_free":
        return {
            "claim": key,
            "allowed": fat_r < Decimal("0.5") and fat_s < Decimal("0.5"),
            "rule": "21 CFR 101.62(b)(1)",
        }

    if key == "low_fat":
        if is_meal_or_main_dish:
            per_100g = (fat_r / racc_dec) * Decimal("100")
            fat_cal_pct = ((fat_r * Decimal("9")) / cal_r) * Decimal("100") if cal_r > 0 else Decimal("0")
            return {
                "claim": key,
                "allowed": per_100g <= Decimal("3") and fat_cal_pct <= Decimal("30"),
                "rule": "21 CFR 101.62(b)(3)",
            }
        passed, per_50g = _evaluate_small_racc_threshold(
            amount_per_racc=fat_r,
            threshold=Decimal("3"),
            racc_g_or_ml=racc_dec,
            is_small_racc=small_racc,
        )
        return {
            "claim": key,
            "allowed": passed,
            "small_racc_50g_check": small_racc,
            "per_50g": per_50g,
            "rule": "21 CFR 101.62(b)(2)",
        }

    if key == "saturated_fat_free":
        return {
            "claim": key,
            "allowed": sat_r < Decimal("0.5") and trans_r < Decimal("0.5"),
            "rule": "21 CFR 101.62(c)(1)",
        }

    if key == "low_saturated_fat":
        if cal_r <= 0:
            raise ValueError("calories_per_racc must be positive for low_saturated_fat evaluation")
        sat_cal_pct = ((sat_r * Decimal("9")) / cal_r) * Decimal("100")
        allowed = sat_r <= Decimal("1") and sat_cal_pct <= Decimal("15")
        return {
            "claim": key,
            "allowed": allowed,
            "saturated_fat_cal_pct": float(sat_cal_pct.quantize(Decimal("0.01"))),
            "total_fat_disclosure_required": fat_r > Decimal("3"),
            "cholesterol_disclosure_required": chol_r >= Decimal("2"),
            "rule": "21 CFR 101.62(c)(2)",
        }

    if key in ("cholesterol_free", "low_cholesterol"):
        chol_limit = Decimal("2") if key == "cholesterol_free" else Decimal("20")
        if key == "cholesterol_free":
            chol_ok = chol_r < chol_limit and chol_s < chol_limit
        else:
            chol_ok, _ = _evaluate_small_racc_threshold(
                amount_per_racc=chol_r,
                threshold=chol_limit,
                racc_g_or_ml=racc_dec,
                is_small_racc=small_racc,
            )
        sat_ok = sat_r <= Decimal("2")
        fat_50g = _per_50g_amount(fat_r, racc_dec) if small_racc else Decimal("0")
        fat_disclosure = fat_r > Decimal("13") or fat_s > Decimal("13") or fat_50g > Decimal("13")
        return {
            "claim": key,
            "allowed": chol_ok and sat_ok,
            "total_fat_disclosure_required": fat_disclosure,
            "rule": "21 CFR 101.62(d)(1)" if key == "cholesterol_free" else "21 CFR 101.62(d)(2)",
        }

    if key in ("good_source", "high", "excellent_source"):
        if nutrient_key is None or nutrient_per_racc is None:
            raise ValueError("nutrient_key and nutrient_per_racc required for good_source/high claim")
        ref_val = DRVS["adults_4plus"].get(nutrient_key) or RDIS["adults_4plus"].get(nutrient_key)
        if ref_val is None:
            raise ValueError(f"Unknown nutrient_key '{nutrient_key}' for %DV claim")
        raw_pct = (to_decimal(nutrient_per_racc) / ref_val) * Decimal("100")
        if key == "good_source":
            allowed = Decimal("10") <= raw_pct < Decimal("20")
            rule = "21 CFR 101.54(c)"
        else:
            allowed = raw_pct >= Decimal("20")
            rule = "21 CFR 101.54(b)"
        return {
            "claim": key,
            "allowed": allowed,
            "dv_pct_exact": float(raw_pct.quantize(Decimal("0.01"))),
            "rule": rule,
        }

    if key in ("reduced_calorie", "reduced_sodium", "reduced_fat"):
        if reference_value is None or product_value is None:
            raise ValueError("reference_value and product_value required for relative claims")
        ref_d = to_decimal(reference_value)
        prod_d = to_decimal(product_value)
        pct_red = ((ref_d - prod_d) / ref_d) * Decimal("100") if ref_d > 0 else Decimal("0")
        return {
            "claim": key,
            "allowed": pct_red >= Decimal("25"),
            "reduction_pct": float(pct_red.quantize(Decimal("0.01"))),
            "rule": "21 CFR 101.60-101.62 (>=25% reduction)",
        }

    if key == "gluten_free":
        ppm_dec = to_decimal(gluten_ppm if gluten_ppm is not None else 0)
        allowed = (not has_unprocessed_gluten_grain) and (ppm_dec < Decimal("20"))
        return {
            "claim": key,
            "allowed": allowed,
            "wheat_processing_disclosure_required": allowed and declares_wheat_ingredient,
            "rule": "21 CFR 101.91",
        }

    raise ValueError(f"Unsupported nutrient content claim: {claim}")
