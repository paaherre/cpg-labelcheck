"""Tests de integridad para parsing eCFR XML y snapshot SQLite."""

from pathlib import Path

from scripts.normalize_preview import parse_ecfr_sections


def test_parse_ecfr_sections_extracts_div8(tmp_path: Path) -> None:
    sample_xml = tmp_path / "sample.xml"
    sample_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <ECFR>
          <DIV5 N="101" TYPE="PART">
            <DIV8 N="§ 101.9" TYPE="SECTION">
              <HEAD>§ 101.9 Nutrition labeling of food.</HEAD>
              <P>(c)(1) Calories shall be declared to the nearest 5-calorie increment up to 50 calories.</P>
            </DIV8>
          </DIV5>
        </ECFR>
        """,
        encoding="utf-8",
    )
    sections = parse_ecfr_sections(sample_xml, "101")
    assert len(sections) == 1
    assert sections[0]["part"] == "101"
    assert sections[0]["section"] == "§ 101.9"
    assert "Calories" in sections[0]["full_text"]
