"""Deterministic regulatory and nutrition compliance engine (0% LLMs)."""

from cpg_labelcheck.engine.cosmetics import evaluate_cosmetic_ingredient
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
from cpg_labelcheck.engine.racc import (
    RACC_CATALOG,
    analyze_container_serving,
    analyze_discrete_unit_serving,
    evaluate_nutrient_claim,
    round_servings_per_container,
)
from cpg_labelcheck.engine.runner import evaluate_case
from cpg_labelcheck.engine.usda import compute_usda_nutrition_facts, get_food_per_100g

__all__ = [
    "RACC_CATALOG",
    "analyze_container_serving",
    "analyze_discrete_unit_serving",
    "compute_atwater_calories",
    "compute_drv_dv_pct",
    "compute_nutrition_facts",
    "compute_rdi_dv_pct",
    "compute_usda_nutrition_facts",
    "evaluate_case",
    "evaluate_cosmetic_ingredient",
    "evaluate_nutrient_claim",
    "evaluate_simplified_format",
    "get_food_per_100g",
    "round_calories",
    "round_cholesterol",
    "round_fat",
    "round_fluoride",
    "round_gram_macro",
    "round_servings_per_container",
    "round_sodium",
    "round_vitamin_mineral_dv_pct",
]
