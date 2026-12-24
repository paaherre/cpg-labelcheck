"""Unit tests for FALCPA / FASTER Act Big 9 allergens & FDA Jan 2025 5th Ed. guidance."""

from cpg_rulecheck.engine.allergens import evaluate_allergens


def test_hidden_derivatives_and_faster_act_sesame() -> None:
    res = evaluate_allergens(
        ingredients="Rolled oats, Honey, Tahini, Sodium caseinate",
    )
    assert res["compliant"] is False
    keys = {d["allergen"] for d in res["detected_allergens"]}
    assert keys == {"sesame", "milk"}
    assert len(res["issues"]) == 2
    assert "Contains: Sesame, Milk." == res["recommended_contains_statement"]

    # Same ingredients become compliant with explicit parentheticals or Contains statement
    ok_contains = evaluate_allergens(
        ingredients="Rolled oats, Honey, Tahini, Sodium caseinate",
        contains_statement="Contains: Milk, Sesame",
    )
    assert ok_contains["compliant"] is True

    ok_parens = evaluate_allergens(
        ingredients="Rolled oats, Honey, Tahini (sesame), Sodium caseinate (milk)",
    )
    assert ok_parens["compliant"] is True


def test_fda_jan_2025_tree_nuts_coconut_and_non_allergen_false_positives() -> None:
    # Buckwheat, cocoa butter, almond milk, coconut oil -> ONLY Almond is a major allergen
    plant = evaluate_allergens(
        ingredients="Buckwheat flour, Cocoa butter, Almond milk, Coconut oil",
    )
    assert plant["compliant"] is True
    assert [d["allergen"] for d in plant["detected_allergens"]] == ["tree_nuts"]
    assert plant["detected_allergens"][0]["species"] == ["Almond"]
    assert any("Jan 6, 2025" in n for n in plant["advisory_notes"])

    # Including Coconut in Contains statement violates Jan 2025 5th Edition Guidance
    bad_coconut = evaluate_allergens(
        ingredients="Almond flour, Coconut flakes",
        contains_statement="Contains: Almond, Coconut",
    )
    assert bad_coconut["compliant"] is False
    assert any("Coconut" in i for i in bad_coconut["issues"])

    # Generic 'Tree Nuts' fails specific species mandate
    vague_nut = evaluate_allergens(
        ingredients="Cashews, Honey",
        contains_statement="Contains: Tree Nuts",
    )
    assert vague_nut["compliant"] is False
    assert any("343(w)(2)" in i for i in vague_nut["issues"])


def test_refined_oil_exemption_and_contains_completeness() -> None:
    # Highly refined soybean oil is exempt; toasted sesame oil is NOT exempt (contains 'sesame' explicitly)
    oils = evaluate_allergens(
        ingredients="White rice, Highly refined soybean oil, Toasted sesame oil",
    )
    assert oils["compliant"] is True
    assert oils["exempt_refined_oils"] == [
        {"ingredient": "Highly refined soybean oil", "allergen": "Soy"}
    ]
    assert [d["allergen"] for d in oils["detected_allergens"]] == ["sesame"]

    # Unrefined sesame oil alias 'Gingelly oil' lacks common name 'sesame' -> fails
    gingelly = evaluate_allergens(
        ingredients="White rice, Highly refined soybean oil, Gingelly oil",
    )
    assert gingelly["compliant"] is False
    assert any("Sesame" in i for i in gingelly["issues"])

    # Partial Contains statement omitting Milk from Whey (milk) must fail
    partial = evaluate_allergens(
        ingredients="Enriched wheat flour, Whey (milk)",
        contains_statement="Contains: Wheat",
    )
    assert partial["compliant"] is False
    assert any("Milk" in i for i in partial["issues"])

    # Mollusks flagged as non-US major allergen informational note
    mollusk = evaluate_allergens(ingredients="Clam broth, Sea salt")
    assert mollusk["compliant"] is True
    assert mollusk["detected_allergens"] == []
    assert any("mollusk" in n.lower() for n in mollusk["advisory_notes"])

    # Hidden tree-nut and fish derivatives without parenthetical species fail
    hidden_fancy = evaluate_allergens(ingredients="Dark chocolate, Marzipan, Surimi")
    assert hidden_fancy["compliant"] is False
    assert len(hidden_fancy["issues"]) == 2
