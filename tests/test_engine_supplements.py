"""Unit tests for 21 CFR §101.36 Dietary Supplement Facts compliance rules."""

import pytest

from cpg_rulecheck.engine.supplements import (
    SUPPLEMENT_VITAMIN_MINERAL_ORDER,
    evaluate_supplement_facts,
)


def test_supplement_rounding_zero_suppression_and_less_than_1_pct() -> None:
    res = evaluate_supplement_facts(
        serving_size="2 Capsules",
        b2_nutrients={
            "calories": 3.0,              # <5 -> 0 -> MUST be omitted under §101.36(b)(2)(i)
            "sodium_mg": 2.0,             # <5 -> 0 -> MUST be omitted
            "calcium_mg": 15.0,           # 15/1300 = 1.15% < 2% -> MUST be omitted
            "total_carbohydrate_g": 1.0,  # 1/275 = 0.36% -> >=0.5g declared as 1 g, %DV="<1%"
            "vitamin_d_mcg": 25.0,        # 25/20 = 125% -> nearest 1% = "125%"
            "zinc_mg": 1.9,               # 1.9/11 = 17.27% -> nearest 1% = "17%" (NOT 15%!)
        },
    )
    assert res["compliant"] is True
    assert set(res["omitted_zero_b2_ingredients"]) == {"calories", "sodium_mg", "calcium_mg"}

    by_key = {row["key"]: row for row in res["declared_b2_ingredients"]}
    assert by_key["total_carbohydrate_g"]["dv_display"] == "<1%"
    assert by_key["zinc_mg"]["dv_display"] == "17%"
    assert by_key["vitamin_d_mcg"]["dv_display"] == "125%"


def test_supplement_order_vitamin_d_unit_and_elemental_weight() -> None:
    # Calcium declared before Choline violates §101.36(b)(2)(i)(B); Vit D IU-only violates (b)(2)(ii)(B)
    bad = evaluate_supplement_facts(
        b2_nutrients={"vitamin_d_mcg": 20, "calcium_mg": 200, "choline_mg": 55},
        declared_b2_order=["vitamin_d_mcg", "calcium_mg", "choline_mg"],
        vitamin_d_unit="iu_only",
        source_weights_check=[
            {"ingredient": "calcium_mg", "declared_mg": 500, "declared_basis": "salt", "source_compound": "Calcium carbonate"}
        ],
    )
    assert bad["compliant"] is False
    assert len(bad["issues"]) == 3
    assert SUPPLEMENT_VITAMIN_MINERAL_ORDER.index("choline_mg") < SUPPLEMENT_VITAMIN_MINERAL_ORDER.index("calcium_mg")
    assert SUPPLEMENT_VITAMIN_MINERAL_ORDER.index("chloride_mg") < SUPPLEMENT_VITAMIN_MINERAL_ORDER.index("sodium_mg")


def test_proprietary_blend_and_botanical_plant_part_rules() -> None:
    # Missing plant_part on Ashwagandha, (b)(2) Vitamin C inside blend, unsorted blend weights, wrong total sum
    bad_blend = evaluate_supplement_facts(
        other_ingredients=[{"name": "Ashwagandha", "amount": 300, "unit": "mg"}],
        proprietary_blends=[
            {
                "name": "Immune Matrix",
                "declared_total_mg": 500,
                "ingredients": [
                    {"name": "L-Theanine", "amount_mg": 100},
                    {"name": "Turmeric", "amount_mg": 250, "plant_part": "rhizome"},
                    {"name": "Vitamin C", "amount_mg": 60},
                ],
            }
        ],
    )
    assert bad_blend["compliant"] is False
    assert len(bad_blend["issues"]) == 4  # missing plant part, (b)(2) in blend, descending order, sum mismatch

    # Negative nutrient must raise ValueError
    with pytest.raises(ValueError):
        evaluate_supplement_facts(b2_nutrients={"zinc_mg": -1})
