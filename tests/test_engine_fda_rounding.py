"""Unit tests for deterministic 21 CFR §101.9 rounding, %DV, and Atwater math."""

import pytest

from cpg_labelcheck.engine.fda_rounding import (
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
    round_vitamin_mineral_dv_pct,
)


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0, 0),
        (4.9, 0),
        (5.0, 5),
        (47.4, 45),
        (47.5, 50),
        (50.0, 50),
        (54.9, 50),
        (55.0, 60),
        (65.0, 70),
        (136.0, 140),
    ],
)
def test_round_calories_boundaries(raw: float, expected: int) -> None:
    assert round_calories(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0.49, 0),
        (0.5, 0.5),
        (3.74, 3.5),
        (4.74, 4.5),
        (4.75, 5),
        (5.0, 5),
        (5.49, 5),
        (5.5, 6),
    ],
)
def test_round_fat_boundaries(raw: float, expected: int | float) -> None:
    assert round_fat(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0, 0),
        (1.99, 0),
        (2.0, "<5 mg"),
        (4.99, "<5 mg"),
        (5.0, 5),
        (7.5, 10),
        (27.4, 25),
        (27.5, 30),
    ],
)
def test_round_cholesterol_boundaries(raw: float, expected: int | str) -> None:
    assert round_cholesterol(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (4.9, 0),
        (5.0, 5),
        (87.5, 90),
        (138.0, 140),
        (140.0, 140),
        (144.0, 140),
        (145.0, 150),
    ],
)
def test_round_sodium_boundaries(raw: float, expected: int) -> None:
    assert round_sodium(raw) == expected


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        (0.49, 0),
        (0.5, "<1 g"),
        (0.99, "<1 g"),
        (1.0, 1),
        (2.5, 3),
    ],
)
def test_round_gram_macro(raw: float, expected: int | str) -> None:
    assert round_gram_macro(raw) == expected


def test_round_fluoride_tiers() -> None:
    assert round_fluoride(0.09) == 0
    assert round_fluoride(0.35) == 0.4
    assert round_fluoride(0.85) == 0.8
    assert round_fluoride(0.9) == 1


def test_vitamin_mineral_dv_three_tier_rounding() -> None:
    assert round_vitamin_mineral_dv_pct(1.99) == 0
    assert round_vitamin_mineral_dv_pct(2.0) == 2
    assert round_vitamin_mineral_dv_pct(8.5) == 8
    assert round_vitamin_mineral_dv_pct(9.0) == 10
    assert round_vitamin_mineral_dv_pct(12.4) == 10
    assert round_vitamin_mineral_dv_pct(12.5) == 15
    assert round_vitamin_mineral_dv_pct(54.9) == 50
    assert round_vitamin_mineral_dv_pct(55.0) == 60
    assert compute_rdi_dv_pct("vitamin_d_mcg", 1.7) == 8
    assert compute_rdi_dv_pct("calcium_mg", 280) == 20
    assert compute_rdi_dv_pct("iron_mg", 11.7) == 70


def test_drv_dv_and_atwater_sugar_alcohols() -> None:
    assert compute_drv_dv_pct("sodium_mg", 140) == 6
    assert compute_drv_dv_pct("cholesterol_mg", "<5 mg", actual_amount=3.4) == 1

    atw = compute_atwater_calories(
        protein_g=10,
        total_fat_g=2,
        total_carbohydrate_g=20,
        soluble_nondigestible_carb_g=4,
        sugar_alcohols_g={"erythritol": 8},
    )
    assert atw["calories_raw"] == 98.0
    assert atw["calories_declared"] == 100


def test_simplified_format_and_full_panel() -> None:
    plain_tea = {"calories": 1, "sodium_mg": 2, "potassium_mg": 15}
    simp = evaluate_simplified_format(plain_tea)
    assert simp["simplified_format_eligible"] is True
    assert simp["insignificant_count"] == 15

    panel = compute_nutrition_facts({"calories": 102, "total_fat_g": 2.4, "sodium_mg": 143, "vitamin_d_mcg": 2.5})
    assert panel["calories_declared"] == 100
    assert panel["total_fat_g"] == 2.5
    assert panel["sodium_mg"] == 140
    assert panel["vitamin_d_dv_pct"] == 15


def test_negative_inputs_raise_value_error() -> None:
    with pytest.raises(ValueError):
        round_calories(-1)
    with pytest.raises(ValueError):
        round_fat(-0.1)
    with pytest.raises(ValueError):
        round_sodium(-5)
