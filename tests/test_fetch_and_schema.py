"""Tests de integridad para parsing eCFR XML, Prop 65 CSV/XLSX y snapshot SQLite."""

import zipfile
from pathlib import Path

from scripts.fetch_raw import hash_local_artifact
from scripts.normalize_preview import (
    parse_ecfr_color_additives,
    parse_ecfr_sections,
    parse_prop65_csv,
    parse_prop65_xlsx,
)


def test_parse_ecfr_sections_and_color_additives_extracts_div8(tmp_path: Path) -> None:
    sample_xml = tmp_path / "sample.xml"
    sample_xml.write_text(
        """<?xml version="1.0" encoding="UTF-8"?>
        <ECFR>
          <DIV5 N="74" TYPE="PART">
            <DIV6 N="C" TYPE="SUBPART">
              <HEAD>Subpart C—Cosmetics</HEAD>
              <DIV8 N="§ 74.2340" TYPE="SECTION">
                <HEAD>§ 74.2340 FD&amp;C Red No. 40.</HEAD>
                <P>(b) Uses and restrictions. FD&amp;C Red No. 40 may be safely used in coloring cosmetics generally, including cosmetics intended for use in the area of the eye.</P>
                <P>(c) Labeling. Conform to § 70.25.</P>
              </DIV8>
            </DIV6>
          </DIV5>
        </ECFR>
        """,
        encoding="utf-8",
    )
    sections = parse_ecfr_sections(sample_xml, "74")
    assert len(sections) == 1
    assert sections[0]["section"] == "§ 74.2340"

    colors = parse_ecfr_color_additives(sample_xml, "74")
    assert len(colors) == 1
    assert colors[0]["subpart"] == "cosmetics"
    assert colors[0]["color_name"] == "FD&C Red No. 40"
    assert colors[0]["certification_required"] == 1
    assert "area of the eye" in colors[0]["uses_summary"]


def test_parse_prop65_csv_and_xlsx_and_sha256(tmp_path: Path) -> None:
    csv_file = tmp_path / "p65.csv"
    csv_file.write_text(
        "\n".join(
            [
                "STATE OF CALIFORNIA,,,,,",
                "Chemical,Type of Toxicity,Listing Mechanism,CAS No.,Date Listed,NSRL or MADL (µg/day)a",
                '"Lead [Basis for listing changed]",developmental,FR,---,27-Feb-87,0.5',
                "Lead and lead compounds,cancer,AB,---,1-Oct-92,",
                "   Lead,,,,,15 (oral)",
                '"Di(2-ethylhexyl)phthalate (DEHP)","developmental, male",AB,117-81-7,24-Oct-03,',
                "   Adultb,,,,,410 (oral)",
                '"   Neonatal infant boys, age 0 to 28 daysb",,,,,20 (oral)',
                '"Zineb  Delisted October 29, 1999 [Click here]",cancer,AB,12122-67-7,1-Jan-90,',
                '"a Where a source or product results in exposures...",,,,,',
            ]
        ),
        encoding="utf-8",
    )
    chemicals, safe_harbors = parse_prop65_csv(csv_file)
    assert len(chemicals) == 7
    assert chemicals[2]["parent_chemical"] == "Lead and lead compounds"
    assert chemicals[2]["canonical_name"] == "Lead"
    assert chemicals[-1]["is_delisted"] == 1
    assert chemicals[-1]["delisted_date"] == "October 29, 1999"

    assert len(safe_harbors) == 4
    assert safe_harbors[0]["threshold_type"] == "MADL"
    assert safe_harbors[0]["limit_ug_day"] == 0.5
    assert safe_harbors[1]["threshold_type"] == "NSRL"
    assert safe_harbors[1]["route"] == "oral"
    assert safe_harbors[2]["subpopulation"] == "adult"
    assert safe_harbors[3]["subpopulation"] == "neonatal_0_28d"
    assert safe_harbors[3]["limit_ug_day"] == 20.0

    # Minimal XLSX fixture with inlineStr
    xlsx_file = tmp_path / "sh.xlsx"
    with zipfile.ZipFile(xlsx_file, "w") as zf:
        zf.writestr(
            "xl/worksheets/sheet1.xml",
            """<?xml version="1.0" encoding="UTF-8"?>
            <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
              <sheetData>
                <row r="1"><c r="A1" t="inlineStr"><is><t>Chemical</t></is></c><c r="B1" t="inlineStr"><is><t>NSRL</t></is></c><c r="C1" t="inlineStr"><is><t>MADL</t></is></c></row>
                <row r="2"><c r="A2" t="inlineStr"><is><t>Lead</t></is></c><c r="B2" t="inlineStr"><is><t>15 (oral)</t></is></c><c r="C2" t="inlineStr"><is><t>0.5</t></is></c></row>
              </sheetData>
            </worksheet>""",
        )
    xlsx_rows = parse_prop65_xlsx(xlsx_file)
    assert xlsx_rows == [{"chemical_name": "Lead", "nsrl_raw": "15 (oral)", "madl_raw": "0.5"}]

    art = hash_local_artifact(csv_file, "https://oehha.ca.gov/proposition-65/proposition-65-list")
    assert art["acquisition"] == "manual_browser_download"
    assert len(art["sha256"]) == 64
