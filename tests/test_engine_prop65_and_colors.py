"""Unit and live-snapshot tests for CA Prop 65 and 21 CFR Part 73/74 color additives."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from cpg_rulecheck.engine._snapshot import DEFAULT_SNAPSHOT_PATH
from cpg_rulecheck.engine.color_additives import evaluate_color_additive
from cpg_rulecheck.engine.prop65 import evaluate_prop65_exposure, lookup_prop65_chemical


def _build_regulatory_fixture(db_path: Path) -> None:
    conn = sqlite3.connect(db_path)
    try:
        conn.executescript(
            """
            CREATE TABLE _meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE prop65_chemicals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                raw_name TEXT NOT NULL,
                canonical_name TEXT NOT NULL,
                parent_chemical TEXT NOT NULL,
                toxicity_types TEXT NOT NULL,
                listing_mechanism TEXT NOT NULL,
                cas_no TEXT NOT NULL,
                date_listed TEXT NOT NULL,
                safe_harbor_raw TEXT NOT NULL,
                is_delisted INTEGER NOT NULL,
                delisted_date TEXT NOT NULL
            );
            CREATE TABLE prop65_safe_harbors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chemical_name TEXT NOT NULL,
                cas_no TEXT NOT NULL,
                threshold_type TEXT NOT NULL,
                limit_ug_day REAL,
                unit TEXT NOT NULL,
                route TEXT NOT NULL,
                subpopulation TEXT NOT NULL,
                qualifier TEXT NOT NULL,
                raw_text TEXT NOT NULL
            );
            CREATE TABLE color_additives (
                part TEXT NOT NULL,
                section TEXT NOT NULL,
                subpart TEXT NOT NULL,
                color_name TEXT NOT NULL,
                certification_required INTEGER NOT NULL,
                uses_summary TEXT NOT NULL,
                labeling_summary TEXT NOT NULL,
                has_amendment_notice INTEGER NOT NULL,
                amendment_note TEXT NOT NULL,
                PRIMARY KEY (part, section)
            );
            """
        )
        conn.execute("INSERT INTO _meta VALUES ('manifest_sha256', 'fixture-sha256')")

        p65_chems = [
            ("Lead", "Lead", "", "developmental, female, male", "FR", "---", "27-Feb-87", "0.5", 0, ""),
            ("Lead", "Lead", "Lead and lead compounds", "cancer", "AB", "---", "1-Oct-92", "15 (oral)", 0, ""),
            ("Cadmium", "Cadmium", "", "developmental, male", "SQE", "---", "1-May-97", "4.1 (oral)", 0, ""),
            ("Cadmium", "Cadmium", "Cadmium and cadmium compounds", "cancer", "SQE", "---", "1-Oct-87", "0.05 (inhalation)", 0, ""),
            ("Acrylamide", "Acrylamide", "", "cancer", "AB", "79-06-1", "1-Jan-90", "0.2", 0, ""),
            ("Acrylamide", "Acrylamide", "", "developmental, male", "AB", "79-06-1", "25-Feb-11", "140", 0, ""),
            ("Titanium dioxide (airborne, unbound particles of respirable size)", "Titanium dioxide (airborne, unbound particles of respirable size)", "", "cancer", "LC", "---", "2-Sep-11", "44", 0, ""),
            ("Benzene", "Benzene", "", "cancer", "LC", "71-43-2", "27-Feb-87", "6.4 (oral)", 0, ""),
            ("Benzene", "Benzene", "", "developmental, male", "SQE", "71-43-2", "26-Dec-97", "24 (oral)", 0, ""),
            ("Bisphenol A (BPA)", "Bisphenol A (BPA)", "", "female", "SQE", "80-05-7", "11-May-15", "3 (dermal)", 0, ""),
            ("Mercury and mercury compounds", "Mercury and mercury compounds", "", "developmental", "AB", "---", "1-Jul-90", "", 0, ""),
            ("Zineb Delisted", "Zineb", "", "cancer", "AB", "12122-67-7", "1-Jan-90", "", 1, "October 29, 1999"),
            ("Di(2-ethylhexyl)phthalate (DEHP)", "Di(2-ethylhexyl)phthalate (DEHP)", "", "developmental, male", "AB", "117-81-7", "24-Oct-03", "", 0, ""),
        ]
        conn.executemany(
            "INSERT INTO prop65_chemicals (raw_name, canonical_name, parent_chemical, toxicity_types, listing_mechanism, cas_no, date_listed, safe_harbor_raw, is_delisted, delisted_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            p65_chems,
        )

        p65_sh = [
            ("Lead", "---", "MADL", 0.5, "ug/day", "general", "general", "", "0.5"),
            ("Lead", "---", "NSRL", 15.0, "ug/day", "oral", "general", "oral", "15 (oral)"),
            ("Cadmium", "---", "MADL", 4.1, "ug/day", "oral", "general", "oral", "4.1 (oral)"),
            ("Cadmium", "---", "NSRL", 0.05, "ug/day", "inhalation", "general", "inhalation", "0.05 (inhalation)"),
            ("Acrylamide", "79-06-1", "NSRL", 0.2, "ug/day", "general", "general", "", "0.2"),
            ("Acrylamide", "79-06-1", "MADL", 140.0, "ug/day", "general", "general", "", "140"),
            ("Titanium dioxide (airborne, unbound particles of respirable size)", "---", "NSRL", 44.0, "ug/day", "inhalation", "general", "diameters of 8 um or less", "44"),
            ("Benzene", "71-43-2", "NSRL", 6.4, "ug/day", "oral", "general", "oral", "6.4 (oral)"),
            ("Benzene", "71-43-2", "NSRL", 13.0, "ug/day", "inhalation", "general", "inhalation", "13 (inhalation)"),
            ("Benzene", "71-43-2", "MADL", 24.0, "ug/day", "oral", "general", "oral", "24 (oral)"),
            ("Benzene", "71-43-2", "MADL", 49.0, "ug/day", "inhalation", "general", "inhalation", "49 (inhalation)"),
            ("Bisphenol A (BPA)", "80-05-7", "MADL", 3.0, "ug/day", "dermal", "general", "dermal exposure from solid materials", "3"),
            ("Di(2-ethylhexyl)phthalate (DEHP)", "117-81-7", "MADL", 410.0, "ug/day", "oral", "adult", "oral", "410 (oral)"),
            ("Di(2-ethylhexyl)phthalate (DEHP)", "117-81-7", "MADL", 20.0, "ug/day", "oral", "neonatal_0_28d", "oral", "20 (oral)"),
        ]
        conn.executemany(
            "INSERT INTO prop65_safe_harbors (chemical_name, cas_no, threshold_type, limit_ug_day, unit, route, subpopulation, qualifier, raw_text) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            p65_sh,
        )

        colors = [
            ("73", "73.50", "foods", "Ultramarine blue", 0, "coloring salt intended for animal feed", "", 0, ""),
            ("73", "73.2725", "cosmetics", "Ultramarines", 0, "externally applied cosmetics, including cosmetics intended for use in the area of the eye", "", 0, ""),
            ("73", "73.100", "foods", "Cochineal extract; carmine", 0, "foods generally except standards of identity", "carmine", 0, ""),
            ("73", "73.2087", "cosmetics", "Carmine", 0, "cosmetics generally, including cosmetics intended for use in the area of the eye", "carmine", 0, ""),
            ("73", "73.2190", "cosmetics", "Henna", 0, "hair only. It may not be used for coloring the eyelashes or eyebrows, or generally in the area of the eye.", "", 0, ""),
            ("73", "73.575", "foods", "Titanium dioxide", 0, "foods generally, <= 1 percent, standards of identity", "", 0, ""),
            ("74", "74.303", "foods", "FD&C Red No. 3", 1, "foods generally except standards of identity", "", 1, "Link to an amendment published at 90 FR 4634, Jan. 16, 2025."),
            ("74", "74.2333", "cosmetics", "D&C Red No. 33", 1, "cosmetic lip products <= 3 percent; externally applied cosmetics", "", 0, ""),
            ("74", "74.2705", "cosmetics", "FD&C Yellow No. 5", 1, "cosmetics generally, including cosmetics intended for use in the area of the eye", "", 0, ""),
            ("74", "74.2706", "cosmetics", "FD&C Yellow No. 6", 1, "cosmetics generally", "", 0, ""),
        ]
        conn.executemany(
            "INSERT INTO color_additives VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            colors,
        )
        conn.commit()
    finally:
        conn.close()


def test_prop65_hermetic_rules(tmp_path: Path) -> None:
    db = tmp_path / "reg.sqlite"
    _build_regulatory_fixture(db)

    # Exact MADL boundary: 0.01 ppm * 50 g = 0.50 ug/day <= 0.50 -> safe harbor
    lead_ok = evaluate_prop65_exposure(chemical="Lead", ppm=0.01, daily_intake_g=50, db_path=db)
    assert lead_ok["exposure_ug_day"] == 0.5
    assert lead_ok["strictest_limit_ug_day"] == 0.5
    assert lead_ok["governing_endpoint"] == "MADL"
    assert lead_ok["warning_required"] is False

    # 10% over MADL: 0.011 ppm * 50 g = 0.55 ug/day > 0.50 -> warning required
    lead_warn = evaluate_prop65_exposure(chemical="Lead", ppm=0.011, daily_intake_g=50, db_path=db)
    assert lead_warn["warning_required"] is True
    assert lead_warn["margin_ratio"] == 1.1

    # Acrylamide food injunction (CalChamber v. Bonta) vs supplement
    acry_food = evaluate_prop65_exposure(
        chemical="Acrylamide", ppb=200, serving_size_g=30, product_form="food", db_path=db
    )
    assert acry_food["exposure_ug_day"] == 6
    assert acry_food["exceeds_safe_harbor"] is True
    assert acry_food["enforcement_enjoined"] is True
    assert acry_food["warning_required"] is False

    acry_supp = evaluate_prop65_exposure(
        chemical="Acrylamide", ppb=200, serving_size_g=30, product_form="supplement", db_path=db
    )
    assert acry_supp["enforcement_enjoined"] is False
    assert acry_supp["warning_required"] is True

    # Titanium dioxide only applies to airborne unbound respirable form
    tio2_cream = evaluate_prop65_exposure(
        chemical="TiO2", ppm=5000, daily_intake_g=2, product_form="cream_cosmetic", db_path=db
    )
    assert tio2_cream["warning_required"] is False
    assert tio2_cream["status"] == "not_airborne_unbound_form"

    tio2_air = evaluate_prop65_exposure(
        chemical="TiO2", exposure_ug_day=100, route="inhalation", product_form="airborne_powder", airborne_unbound_respirable=True, db_path=db
    )
    assert tio2_air["warning_required"] is True

    # Multi-route additive Benzene rule (Footnote a): 12/24 + 26/49 = 1.0306 > 1.0
    bz_fail = evaluate_prop65_exposure(
        chemical="Benzene", oral_exposure_ug_day=12, inhalation_exposure_ug_day=26, db_path=db
    )
    assert bz_fail["warning_required"] is True
    assert bz_fail["combined_dose_ratio"] > 1.0

    # BPA dermal solid (3 ug/day) vs oral (no oral safe harbor published)
    bpa_dermal = evaluate_prop65_exposure(
        chemical="BPA", exposure_ug_day=2.5, route="dermal", product_form="dermal_solid", db_path=db
    )
    assert bpa_dermal["warning_required"] is False
    bpa_oral = evaluate_prop65_exposure(
        chemical="BPA", exposure_ug_day=0.5, route="oral", product_form="food", db_path=db
    )
    assert bpa_oral["status"] == "listed_no_safe_harbor_published"
    assert bpa_oral["warning_required"] is True

    # Subpopulation differentiation for DEHP
    dehp_adult = evaluate_prop65_exposure(
        chemical="DEHP", exposure_ug_day=100, route="oral", subpopulation="adult", db_path=db
    )
    dehp_neo = evaluate_prop65_exposure(
        chemical="DEHP", exposure_ug_day=100, route="oral", subpopulation="neonatal_0_28d", db_path=db
    )
    assert dehp_adult["warning_required"] is False
    assert dehp_neo["warning_required"] is True

    # Mercury has no published safe harbor; Zineb is delisted
    hg = evaluate_prop65_exposure(chemical="Mercury", exposure_ug_day=0.1, db_path=db)
    assert hg["status"] == "listed_no_safe_harbor_published"
    assert hg["warning_required"] is True

    zineb = evaluate_prop65_exposure(chemical="Zineb", ppm=10, daily_intake_g=100, db_path=db)
    assert zineb["is_delisted"] is True
    assert zineb["warning_required"] is False


def test_color_additives_hermetic_rules(tmp_path: Path) -> None:
    db = tmp_path / "reg.sqlite"
    _build_regulatory_fixture(db)

    # Ultramarine blue: prohibited in human food, allowed in eye shadow, banned in lip balm
    ub_food = evaluate_color_additive(color_name="Ultramarine blue", domain="food", db_path=db)
    assert ub_food["allowed"] is False
    assert ub_food["rule"] == "21 CFR 73.50"

    ub_eye = evaluate_color_additive(color_name="CI 77007", domain="cosmetic", is_eye_area=True, db_path=db)
    assert ub_eye["allowed"] is True
    assert ub_eye["rule"] == "21 CFR 73.2725"

    ub_lip = evaluate_color_additive(color_name="Ultramarines", domain="cosmetic", is_lip_product=True, db_path=db)
    assert ub_lip["allowed"] is False

    # Yellow 5 vs Yellow 6 for eye area
    y5 = evaluate_color_additive(color_name="Tartrazine", domain="cosmetic", is_eye_area=True, db_path=db)
    y6 = evaluate_color_additive(color_name="Yellow 6", domain="cosmetic", is_eye_area=True, db_path=db)
    assert y5["allowed"] is True
    assert y6["allowed"] is False

    # D&C Red No. 33 3% lip cap & no eye area
    r33_ok = evaluate_color_additive(color_name="Red 33", domain="cosmetic", is_lip_product=True, percentage_by_weight=2.8, db_path=db)
    r33_hi = evaluate_color_additive(color_name="Red 33", domain="cosmetic", is_lip_product=True, percentage_by_weight=3.2, db_path=db)
    assert r33_ok["allowed"] is True
    assert r33_hi["allowed"] is False

    # Henna banned around eyes
    henna_eye = evaluate_color_additive(color_name="Henna", domain="cosmetic", is_eye_area=True, db_path=db)
    assert henna_eye["allowed"] is False

    # FD&C Red No. 3 food carries 90 FR 4634 notice & not authorized for cosmetics
    r3_food = evaluate_color_additive(color_name="Red 3", domain="food", db_path=db)
    r3_cos = evaluate_color_additive(color_name="Red 3", domain="cosmetic", db_path=db)
    assert r3_food["allowed"] is True
    assert any("90 FR 4634" in w for w in r3_food["warnings"])
    assert r3_cos["allowed"] is False


def test_live_snapshot_prop65_and_colors() -> None:
    if not DEFAULT_SNAPSHOT_PATH.exists():
        pytest.skip(f"Snapshot {DEFAULT_SNAPSHOT_PATH} not built yet")

    ar = lookup_prop65_chemical("Arsenic")
    assert ar["listed"] is True
    assert any(s["route"] == "inhalation" and s["limit_ug_day"] == 0.06 for s in ar["safe_harbors"])

    s_nitrate_under = evaluate_color_additive(
        color_name="Silver nitrate",
        domain="cosmetic",
        is_eye_area=True,
        is_professional_use=True,
        consumer_under_16=True,
        percentage_by_weight=3.0,
    )
    assert s_nitrate_under["allowed"] is False

    s_nitrate_ok = evaluate_color_additive(
        color_name="Silver nitrate",
        domain="cosmetic",
        is_eye_area=True,
        is_professional_use=True,
        consumer_under_16=False,
        percentage_by_weight=3.5,
    )
    assert s_nitrate_ok["allowed"] is True
    assert s_nitrate_ok["rule"] == "21 CFR 73.2550"

    silver_nail = evaluate_color_additive(
        color_name="Silver",
        domain="cosmetic",
        is_nail_polish=True,
        percentage_by_weight=0.8,
    )
    assert silver_nail["allowed"] is True
    assert silver_nail["rule"] == "21 CFR 73.2500"
