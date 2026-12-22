"""Tests for USDA SQLite lookup, 50-case benchmark suite, and benchmark runner."""

import json
import os
import sqlite3
from pathlib import Path

import pytest

from bench.run_benchmark import (
    DEFAULT_CASES_PATH,
    _load_dotenv_if_present,
    build_comparative_report,
    export_copy_paste_batches,
    format_markdown_summary,
    load_cases,
    run_engine_benchmark,
    run_predictions_benchmark,
    score_case,
    summarize_results,
)
from cpg_labelcheck.engine.usda import DEFAULT_SNAPSHOT_PATH, compute_usda_nutrition_facts


def _build_fixture_sqlite(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE usda_foods (
                fdc_id INTEGER PRIMARY KEY,
                description TEXT NOT NULL,
                data_type TEXT NOT NULL,
                food_category TEXT,
                publication_date TEXT
            );
            CREATE TABLE usda_food_nutrients (
                fdc_id INTEGER NOT NULL,
                nutrient_id INTEGER NOT NULL,
                nutrient_name TEXT NOT NULL,
                unit_name TEXT NOT NULL,
                amount REAL,
                PRIMARY KEY (fdc_id, nutrient_id)
            );
            """
        )
        conn.execute(
            "INSERT INTO usda_foods VALUES (999001, 'Test Oat Base', 'Foundation', 'Cereal', '2026-01-01')"
        )
        conn.executemany(
            "INSERT INTO usda_food_nutrients VALUES (?, ?, ?, ?, ?)",
            [
                (999001, 2047, "Energy (Atwater General Factors)", "kcal", 380.0),
                (999001, 1004, "Total lipid (fat)", "g", 6.0),
                (999001, 1005, "Carbohydrate, by difference", "g", 68.0),
                (999001, 1003, "Protein", "g", 13.0),
                (999001, 1093, "Sodium, Na", "mg", 2.0),
                (999001, 1087, "Calcium, Ca", "mg", 50.0),
            ],
        )
        conn.commit()
    finally:
        conn.close()


def test_usda_hermetic_fixture_scaling(tmp_path: Path) -> None:
    db_path = tmp_path / "mini.sqlite"
    _build_fixture_sqlite(db_path)

    panel = compute_usda_nutrition_facts([{"fdc_id": 999001, "grams": 40}], db_path=db_path)
    assert panel["calories_declared"] == 150  # 380 * 0.4 = 152 -> 150
    assert panel["total_fat_g"] == 2.5  # 6.0 * 0.4 = 2.4 -> 2.5
    assert panel["total_carbohydrate_g"] == 27  # 68 * 0.4 = 27.2 -> 27
    assert panel["protein_g"] == 5  # 13 * 0.4 = 5.2 -> 5
    assert panel["sodium_mg"] == 0  # 2 * 0.4 = 0.8 -> 0


def test_benchmark_has_50_unique_cases_and_100pct_engine_pass() -> None:
    if not DEFAULT_SNAPSHOT_PATH.exists():
        pytest.skip(f"Snapshot {DEFAULT_SNAPSHOT_PATH} not built yet")

    cases = load_cases(DEFAULT_CASES_PATH)
    assert len(cases) == 50
    assert len({c["id"] for c in cases}) == 50

    results = run_engine_benchmark(cases)
    summary = summarize_results(results, "deterministic-engine")
    assert summary["passed"] == 50
    assert summary["failed"] == 0
    assert summary["accuracy_pct"] == 100.0


def test_benchmark_scoring_handles_bool_vs_int_and_predictions_file(tmp_path: Path) -> None:
    # Ensure Python bool/int equivalence bug (True == 1) is caught
    case = {
        "id": "bool-check",
        "domain": "21_cfr_700",
        "expected": {"allowed": True, "rule": "test"},
    }
    assert score_case(case, {"allowed": 1})["passed"] is False
    assert score_case(case, {"allowed": True})["passed"] is True

    # Ensure accepted_alternatives and float_tolerance behave cleanly
    alt_case = {
        "id": "alt-check",
        "domain": "21_cfr_101_9",
        "expected": {"racc_cups": 0.6667, "total_fat_dv_pct": 21, "rule": "test"},
        "accepted_alternatives": {"total_fat_dv_pct": [20, 21]},
        "float_tolerance": {"racc_cups": 0.01},
    }
    assert score_case(alt_case, {"racc_cups": 0.67, "total_fat_dv_pct": 20})["passed"] is True
    assert score_case(alt_case, {"racc_cups": 0.67, "total_fat_dv_pct": 19})["passed"] is False

    preds_file = tmp_path / "preds.jsonl"
    preds_file.write_text(json.dumps({"id": "cfr101-cal-low", "prediction": {"calories_declared": 5}}) + "\n", encoding="utf-8")
    cases = load_cases(DEFAULT_CASES_PATH)[:2]
    scored = run_predictions_benchmark(cases, preds_file)
    summary = summarize_results(scored, "mock-llm")
    assert summary["passed"] == 0
    assert summary["failed"] == 2
    md = format_markdown_summary(summary)
    assert "## Benchmark Results" in md
    assert "cfr101-cal-low" in md


def test_comparative_report_and_copy_paste_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if not DEFAULT_SNAPSHOT_PATH.exists():
        pytest.skip(f"Snapshot {DEFAULT_SNAPSHOT_PATH} not built yet")

    cases = load_cases(DEFAULT_CASES_PATH)
    results_dir = tmp_path / "results"
    results_dir.mkdir()

    # Export copy-paste batches sized under 3,800 chars
    batches = export_copy_paste_batches(cases, out_dir=results_dir)
    assert len(batches) == 7
    assert all(len(b.read_text(encoding="utf-8")) <= 3800 for b in batches)

    # Simulate a JSON array response saved from a web LLM chat
    mock_json = results_dir / "mock_llm.json"
    mock_json.write_text(
        json.dumps([{"id": "cfr101-cal-low", "prediction": {"calories_declared": 0}}]),
        encoding="utf-8",
    )

    report = build_comparative_report(cases, results_dir=results_dir)
    assert "| **cpg-labelcheck (deterministic)** | 50/50 | **100.0%** |" in report
    assert "| **mock_llm** | 1/50 | **2.0%** |" in report
    assert "## Sample LLM Regulatory Failures" in report

    # Verify dotenv loader does not override existing env vars
    env_file = tmp_path / ".env"
    env_file.write_text("TEST_CPG_VAR=from_dotenv\nEXISTING_CPG_VAR=ignored\n", encoding="utf-8")
    monkeypatch.setenv("EXISTING_CPG_VAR", "from_env")
    monkeypatch.delenv("TEST_CPG_VAR", raising=False)
    _load_dotenv_if_present(env_file)
    assert os.environ["TEST_CPG_VAR"] == "from_dotenv"
    assert os.environ["EXISTING_CPG_VAR"] == "from_env"

