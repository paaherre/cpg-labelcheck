"""Deterministic regulatory and nutrition compliance engine (0% LLMs)."""

from cpg_rulecheck.engine.allergens import evaluate_allergens
from cpg_rulecheck.engine.auditor import audit_sku, render_audit_markdown
from cpg_rulecheck.engine.color_additives import evaluate_color_additive
from cpg_rulecheck.engine.cosmetics import evaluate_cosmetic_ingredient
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
    round_vitamin_mineral_dv_pct,
)
from cpg_rulecheck.engine.prop65 import evaluate_prop65_exposure, lookup_prop65_chemical
from cpg_rulecheck.engine.racc import (
    RACC_CATALOG,
    analyze_container_serving,
    analyze_discrete_unit_serving,
    evaluate_nutrient_claim,
    round_servings_per_container,
)
from cpg_rulecheck.engine.runner import evaluate_case
from cpg_rulecheck.engine.supplements import evaluate_supplement_facts
from cpg_rulecheck.engine.usda import compute_usda_nutrition_facts, get_food_per_100g

__all__ = [
    "RACC_CATALOG",
    "analyze_container_serving",
    "analyze_discrete_unit_serving",
    "audit_sku",
    "compute_atwater_calories",
    "compute_drv_dv_pct",
    "compute_nutrition_facts",
    "compute_rdi_dv_pct",
    "compute_usda_nutrition_facts",
    "evaluate_allergens",
    "evaluate_case",
    "evaluate_color_additive",
    "evaluate_cosmetic_ingredient",
    "evaluate_nutrient_claim",
    "evaluate_prop65_exposure",
    "evaluate_simplified_format",
    "evaluate_supplement_facts",
    "get_food_per_100g",
    "lookup_prop65_chemical",
    "render_audit_markdown",
    "round_calories",
    "round_cholesterol",
    "round_fat",
    "round_fluoride",
    "round_gram_macro",
    "round_servings_per_container",
    "round_sodium",
    "round_vitamin_mineral_dv_pct",
]
