"""Unit tests for 21 CFR §101.12 RACC, claims, and 21 CFR Part 700 cosmetics."""

import pytest

from cpg_labelcheck.engine.cosmetics import evaluate_cosmetic_ingredient
from cpg_labelcheck.engine.racc import (
    analyze_container_serving,
    analyze_discrete_unit_serving,
    evaluate_nutrient_claim,
    round_servings_per_container,
)


def test_container_serving_single_dual_and_over300() -> None:
    # 20 fl oz (591 mL) soda vs 360 mL RACC -> <200% -> 1 serving
    bev = analyze_container_serving(category_key="beverage_carbonated", package_total=591)
    assert bev["servings_per_container"] == 1
    assert bev["is_single_serving"] is True
    assert bev["dual_column_required"] is False
    assert bev["dual_column_voluntary"] is True  # 164% > 150%

    # Pint ice cream (2 cups) vs 2/3 cup RACC -> 300% -> 3 servings + dual column
    pint = analyze_container_serving(category_key="ice_cream", package_total=2)
    assert pint["racc_cups"] == 0.6667
    assert pint["servings_per_container"] == 3
    assert pint["dual_column_required"] is True

    # 70 g chips vs 30 g RACC -> 233% -> 2.5 servings + dual column
    chips_70 = analyze_container_serving(category_key="snacks_chips", package_total=70)
    assert chips_70["servings_per_container"] == 2.5
    assert chips_70["dual_column_required"] is True

    # 140 g chips vs 30 g RACC -> 467% -> 4.5 servings, no dual column
    chips_140 = analyze_container_serving(category_key="snacks_chips", package_total=140)
    assert chips_140["servings_per_container"] == 4.5
    assert chips_140["dual_column_required"] is False


def test_discrete_unit_serving_tiers() -> None:
    # <=50% RACC: 10 g crackers vs 30 g RACC -> 3 crackers
    crackers = analyze_discrete_unit_serving(unit_weight_g=10, racc_g=30)
    assert crackers["serving_units"] == 3
    assert crackers["dual_column_required"] is False

    # >50% to <67%: 19 g cookie vs 30 g RACC -> 1 or 2
    cookie = analyze_discrete_unit_serving(unit_weight_g=19, racc_g=30)
    assert cookie["allowed_unit_counts"] == [1, 2]

    # 67% to <200%: 40 g muffin vs 110 g RACC? Wait: 85 g muffin -> 77% -> 1 unit
    muffin_85 = analyze_discrete_unit_serving(unit_weight_g=85, racc_g=110)
    assert muffin_85["serving_units"] == 1

    # 200% to 300%: 240 g jumbo muffin vs 110 g RACC -> 1/2 + dual column
    muffin_240 = analyze_discrete_unit_serving(unit_weight_g=240, racc_g=110)
    assert muffin_240["serving_fraction"] == "1/2"
    assert muffin_240["dual_column_required"] is True
    assert muffin_240["dual_column_basis"] == "per_serving_and_per_unit"


def test_servings_per_container_rounding() -> None:
    assert round_servings_per_container(2.33) == 2.5
    assert round_servings_per_container(4.75) == 5
    assert round_servings_per_container(12.25) == 12


def test_nutrient_content_and_gluten_free_claims() -> None:
    # Small RACC 50g rule blocks low calorie dressing and low sodium mustard
    dressing = evaluate_nutrient_claim(claim="low_calorie", racc_g_or_ml=30, calories_per_racc=35)
    assert dressing["allowed"] is False
    assert dressing["per_50g"] == 58.33

    mustard = evaluate_nutrient_claim(claim="low_sodium", racc_g_or_ml=5, sodium_per_racc_mg=120)
    assert mustard["allowed"] is False
    assert mustard["per_50g"] == 1200.0

    # Low sat fat requires <=1 g AND <=15% kcal from sat fat
    sat = evaluate_nutrient_claim(claim="low_saturated_fat", racc_g_or_ml=30, saturated_fat_per_racc_g=1.0, calories_per_racc=50)
    assert sat["allowed"] is False
    assert sat["saturated_fat_cal_pct"] == 18.0

    # Cholesterol free oil triggers >13 g fat disclosure
    oil = evaluate_nutrient_claim(
        claim="cholesterol_free",
        racc_g_or_ml=14,
        cholesterol_per_racc_mg=0,
        saturated_fat_per_racc_g=1.0,
        total_fat_per_racc_g=14.0,
    )
    assert oil["allowed"] is True
    assert oil["total_fat_disclosure_required"] is True

    # Good source vs high
    gs = evaluate_nutrient_claim(claim="good_source", nutrient_key="calcium_mg", nutrient_per_racc=220)
    assert gs["allowed"] is True
    hi = evaluate_nutrient_claim(claim="high", nutrient_key="calcium_mg", nutrient_per_racc=220)
    assert hi["allowed"] is False

    # Gluten free with processed wheat starch
    gf = evaluate_nutrient_claim(
        claim="gluten_free",
        gluten_ppm=12,
        has_unprocessed_gluten_grain=False,
        declares_wheat_ingredient=True,
    )
    assert gf["allowed"] is True
    assert gf["wheat_processing_disclosure_required"] is True


def test_part_700_cosmetics_rules() -> None:
    assert evaluate_cosmetic_ingredient(ingredient="bithionol")["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="tribromsalan")["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="methylene_chloride")["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="vinyl_chloride", is_aerosol=True)["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="zirconium", is_aerosol=True)["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="zirconium", is_aerosol=False)["allowed"] is True
    assert evaluate_cosmetic_ingredient(ingredient="chloroform", is_residual_solvent=False)["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="chloroform", is_residual_solvent=True)["allowed"] is True

    assert evaluate_cosmetic_ingredient(ingredient="mercury", product_type="general", ppm=0.5)["allowed"] is True
    assert evaluate_cosmetic_ingredient(ingredient="mercury", product_type="general", ppm=1.2)["allowed"] is False
    assert evaluate_cosmetic_ingredient(ingredient="mercury", product_type="eye_area", ppm=40)["allowed"] is True
    assert evaluate_cosmetic_ingredient(ingredient="mercury", product_type="eye_area", ppm=75)["allowed"] is False

    tallow_ok = evaluate_cosmetic_ingredient(
        ingredient="cattle_materials",
        cattle_material_type="tallow",
        insoluble_impurities_pct=0.10,
    )
    assert tallow_ok["allowed"] is True
    tallow_bad = evaluate_cosmetic_ingredient(
        ingredient="cattle_materials",
        cattle_material_type="tallow",
        insoluble_impurities_pct=0.25,
    )
    assert tallow_bad["allowed"] is False

    sun_unq = evaluate_cosmetic_ingredient(ingredient="sunscreen", has_cosmetic_benefit_qualifier=False)
    assert sun_unq["compliant_as_cosmetic_only"] is False
    assert sun_unq["regulated_as"] == "drug"

    sun_qual = evaluate_cosmetic_ingredient(ingredient="sunscreen", has_cosmetic_benefit_qualifier=True)
    assert sun_qual["compliant_as_cosmetic_only"] is True
    assert sun_qual["regulated_as"] == "cosmetic"


def test_missing_required_cosmetic_params_raise() -> None:
    with pytest.raises(ValueError):
        evaluate_cosmetic_ingredient(ingredient="mercury", product_type="eye_area")
    with pytest.raises(ValueError):
        evaluate_cosmetic_ingredient(ingredient="tallow", cattle_material_type="tallow")
