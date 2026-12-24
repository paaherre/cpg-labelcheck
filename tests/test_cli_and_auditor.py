"""Tests for unified SKU auditor, Markdown report output, runner handlers, and CLI."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

import pytest

from cpg_rulecheck import cli
from cpg_rulecheck.engine import evaluate_case
from cpg_rulecheck.engine._snapshot import DEFAULT_SNAPSHOT_PATH
from cpg_rulecheck.engine.auditor import audit_sku, render_audit_markdown


def _build_full_fixture(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE _meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE usda_foods (
                fdc_id INTEGER PRIMARY KEY, description TEXT NOT NULL,
                data_type TEXT NOT NULL, food_category TEXT, publication_date TEXT
            );
            CREATE TABLE usda_food_nutrients (
                fdc_id INTEGER NOT NULL, nutrient_id INTEGER NOT NULL,
                nutrient_name TEXT NOT NULL, unit_name TEXT NOT NULL,
                amount REAL, PRIMARY KEY (fdc_id, nutrient_id)
            );
            CREATE TABLE prop65_chemicals (
                id INTEGER PRIMARY KEY AUTOINCREMENT, raw_name TEXT NOT NULL,
                canonical_name TEXT NOT NULL, parent_chemical TEXT NOT NULL,
                toxicity_types TEXT NOT NULL, listing_mechanism TEXT NOT NULL,
                cas_no TEXT NOT NULL, date_listed TEXT NOT NULL,
                safe_harbor_raw TEXT NOT NULL, is_delisted INTEGER NOT NULL,
                delisted_date TEXT NOT NULL
            );
            CREATE TABLE prop65_safe_harbors (
                id INTEGER PRIMARY KEY AUTOINCREMENT, chemical_name TEXT NOT NULL,
                cas_no TEXT NOT NULL, threshold_type TEXT NOT NULL,
                limit_ug_day REAL, unit TEXT NOT NULL, route TEXT NOT NULL,
                subpopulation TEXT NOT NULL, qualifier TEXT NOT NULL,
                raw_text TEXT NOT NULL
            );
            CREATE TABLE color_additives (
                part TEXT NOT NULL, section TEXT NOT NULL, subpart TEXT NOT NULL,
                color_name TEXT NOT NULL, certification_required INTEGER NOT NULL,
                uses_summary TEXT NOT NULL, labeling_summary TEXT NOT NULL,
                has_amendment_notice INTEGER NOT NULL, amendment_note TEXT NOT NULL,
                PRIMARY KEY (part, section)
            );
            """
        )
        conn.executemany(
            "INSERT INTO _meta VALUES (?, ?)",
            [("manifest_sha256", "abc123def456"), ("ecfr_up_to_date_as_of", "2026-12-22")],
        )
        conn.execute(
            "INSERT INTO usda_foods VALUES (2346396, 'Oats, rolled', 'Foundation', 'Grain', '2026-01-01')"
        )
        conn.executemany(
            "INSERT INTO usda_food_nutrients VALUES (?, ?, ?, ?, ?)",
            [
                (2346396, 1008, "Energy", "kcal", 380.0),
                (2346396, 1004, "Total lipid (fat)", "g", 6.5),
                (2346396, 1005, "Carbohydrate", "g", 68.0),
                (2346396, 1003, "Protein", "g", 13.0),
                (2346396, 1093, "Sodium", "mg", 5.0),
            ],
        )
        conn.execute(
            "INSERT INTO prop65_chemicals (raw_name, canonical_name, parent_chemical, toxicity_types, listing_mechanism, cas_no, date_listed, safe_harbor_raw, is_delisted, delisted_date) VALUES ('Lead', 'Lead', '', 'developmental', 'FR', '---', '27-Feb-87', '0.5', 0, '')"
        )
        conn.execute(
            "INSERT INTO prop65_safe_harbors (chemical_name, cas_no, threshold_type, limit_ug_day, unit, route, subpopulation, qualifier, raw_text) VALUES ('Lead', '---', 'MADL', 0.5, 'ug/day', 'general', 'general', '', '0.5')"
        )
        conn.execute(
            "INSERT INTO color_additives VALUES ('73', '73.100', 'foods', 'Cochineal extract; carmine', 0, 'foods generally except standards of identity', 'carmine', 0, '')"
        )
        conn.execute(
            "INSERT INTO color_additives VALUES ('74', '74.2706', 'cosmetics', 'FD&C Yellow No. 6', 1, 'cosmetics generally', '', 0, '')"
        )
        conn.commit()
    finally:
        conn.close()


def test_audit_sku_food_and_cosmetic_with_cli(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "full.sqlite"
    _build_full_fixture(db)

    food_sku = {
        "name": "Test Oat Bar",
        "product_type": "food",
        "usda_items": [{"fdc_id": 2346396, "grams": 40}],
        "container": {"category_key": "snacks_chips", "package_total": 40},
        "color_additives": [{"color_name": "Carmine"}],
        "prop65_analytes": [{"chemical": "Lead", "ppm": 0.02}],  # 0.02 * 40 = 0.8 > 0.5
    }
    res = audit_sku(food_sku, db_path=db)
    assert res["overall_compliant"] is False
    assert res["failed_count"] == 1
    assert res["provenance"]["llm_calls"] == 0
    assert res["results"]["nutrition_facts"]["calories_declared"] == 150

    md = render_audit_markdown(res)
    assert "# CPG-RuleCheck Compliance Audit: Test Oat Bar" in md
    assert "ACTION REQUIRED" in md

    sku_file = tmp_path / "sku.json"
    sku_file.write_text(json.dumps(food_sku), encoding="utf-8")
    out_md = tmp_path / "report.md"
    exit_code = cli.main(["audit", str(sku_file), "--markdown", "--out", str(out_md), "--db", str(db)])
    assert exit_code == 0
    assert out_md.exists()
    assert "Test Oat Bar" in capsys.readouterr().out

    # Test runner dispatcher operations
    case_res = evaluate_case(
        {"id": "t-p65", "operation": "prop65_check", "input": {"chemical": "Lead", "ppm": 0.005, "daily_intake_g": 40}},
        db_path=db,
    )
    assert case_res["warning_required"] is False

    cos_res = evaluate_case(
        {
            "id": "t-cos",
            "operation": "audit_sku",
            "input": {
                "name": "Eye Shade",
                "product_type": "cosmetic",
                "cosmetic_category": "eye_area",
                "ingredients": ["bithionol"],
                "color_additives": ["Yellow 6"],
            },
        },
        db_path=db,
    )
    assert cos_res["overall_compliant"] is False
    assert cos_res["failed_count"] == 2

    # CLI direct prop65, color, and allergens subcommands
    assert cli.main(["prop65", "--chemical", "Lead", "--ppm", "0.01", "--daily-g", "40", "--db", str(db)]) == 0
    assert cli.main(["color", "--name", "Carmine", "--domain", "food", "--db", str(db)]) == 0
    assert cli.main(["allergens", "--ingredients", "Oats, Tahini, Almond butter", "--contains", "Contains: Almond, Sesame"]) == 0
    sup_json = tmp_path / "sup.json"
    sup_json.write_text(
        json.dumps({"serving_size": "1 Capsule", "b2_nutrients": {"zinc_mg": 1.9}}),
        encoding="utf-8",
    )
    assert cli.main(["supplement", str(sup_json)]) == 0

    alg_case = evaluate_case({"id": "t-alg", "operation": "allergen_check", "input": {"ingredients": "Oats, Whey"}})
    assert alg_case["compliant"] is False

    sup_case = evaluate_case(
        {"id": "t-sup", "operation": "supplement_facts", "input": {"b2_nutrients": {"zinc_mg": 1.9}}}
    )
    assert sup_case["declared_b2_ingredients"][0]["dv_display"] == "17%"


def test_live_example_skus() -> None:
    if not DEFAULT_SNAPSHOT_PATH.exists():
        pytest.skip(f"Snapshot {DEFAULT_SNAPSHOT_PATH} not built yet")

    bar_path = Path("examples/sku_oat_almond_bar.json")
    eye_path = Path("examples/sku_eye_cosmetic.json")
    if not bar_path.exists() or not eye_path.exists():
        pytest.skip("Example SKUs not present")

    bar_res = audit_sku(json.loads(bar_path.read_text(encoding="utf-8")))
    assert bar_res["results"]["nutrition_facts"]["calories_declared"] > 0
    assert bar_res["results"]["allergens"]["compliant"] is True
    assert bar_res["overall_compliant"] is False  # Lead 0.02 * 40 = 0.8 ug/day > 0.5 MADL

    eye_res = audit_sku(json.loads(eye_path.read_text(encoding="utf-8")))
    assert eye_res["overall_compliant"] is False  # Yellow 6 not permitted in eye area + Lead 4 ppm * 0.05 = 0.2 OK

    sup_path = Path("examples/sku_sleep_supplement.json")
    if sup_path.exists():
        sup_res = audit_sku(json.loads(sup_path.read_text(encoding="utf-8")))
        assert sup_res["overall_compliant"] is True
        assert sup_res["results"]["supplement_facts"]["compliant"] is True
        assert "Supplement Facts (`21 CFR § 101.36`" in render_audit_markdown(sup_res)
