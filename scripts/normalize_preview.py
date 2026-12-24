"""Construye un snapshot SQLite local a partir de los archivos crudos descargados.

Valida e indexa:
- Secciones XML de 21 CFR Part 101, Part 700, Part 73 y Part 74 (`cfr_sections`)
- Catalogo estructurado de colorantes FDA Part 73 y Part 74 (`color_additives`)
- Alimentos y nutrientes por 100g de USDA Foundation Foods (`usda_foods`, `usda_food_nutrients`)
- Catalogo oficial California OEHHA Prop 65 (`prop65_chemicals`, `prop65_safe_harbors`, `prop65_xlsx_safe_harbors`)
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sqlite3
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
MANIFEST_PATH = RAW_DIR / "manifest.json"
SNAPSHOT_PATH = PROJECT_ROOT / "data" / "snapshot_preview.sqlite"

_SUBPART_NAMES = {
    "A": "foods",
    "B": "drugs",
    "C": "cosmetics",
    "D": "medical_devices",
}

_DEHP_SUBPOP_MAP = (
    ("neonatal infant boys", "neonatal_0_28d"),
    ("infant boys", "infant_boys_29d_24m"),
    ("adult", "adult"),
)


def parse_ecfr_sections(xml_path: Path, part_number: str) -> list[dict[str, str]]:
    """Extrae secciones (`DIV8` tipo `SECTION`) desde un XML oficial de eCFR."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    sections: list[dict[str, str]] = []

    for node in root.iter():
        if node.tag.endswith("DIV8") and node.attrib.get("TYPE") == "SECTION":
            section_num = node.attrib.get("N", "").strip()
            head_el = next((c for c in node if c.tag.endswith("HEAD")), None)
            heading = "".join(head_el.itertext()).strip() if head_el is not None else ""
            full_text = " ".join("".join(node.itertext()).split())
            sections.append(
                {
                    "part": part_number,
                    "section": section_num,
                    "heading": heading,
                    "full_text": full_text,
                }
            )
    return sections


def parse_ecfr_color_additives(xml_path: Path, part_number: str) -> list[dict[str, Any]]:
    """Extrae metadatos, usos/restricciones y etiquetado de colorantes Part 73/74."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    rows: list[dict[str, Any]] = []

    for div6 in root.iter():
        if not (div6.tag.endswith("DIV6") and div6.attrib.get("TYPE") == "SUBPART"):
            continue
        subpart_code = div6.attrib.get("N", "").strip().upper()
        subpart = _SUBPART_NAMES.get(subpart_code, subpart_code.lower() or "other")

        for sec in div6.iter():
            if not (sec.tag.endswith("DIV8") and sec.attrib.get("TYPE") == "SECTION"):
                continue
            section_id = sec.attrib.get("N", "").replace("§", "").strip()
            head_el = next((c for c in sec if c.tag.endswith("HEAD")), None)
            heading = "".join(head_el.itertext()).strip() if head_el is not None else ""
            color_name = re.sub(r"^§\s*[\dA-Za-z.]+\s*", "", heading).strip().rstrip(".")
            full_text = " ".join("".join(sec.itertext()).split())

            amend_match = re.search(
                r"(Link to an amendment published at [^.]+(?:\.[^.]*){0,1}\.)",
                full_text,
            )
            uses_match = re.search(
                r"\([bc]\)\s*Uses? and restrictions\.\s*(.*?)(?=\s*\([cd]\)\s*Labeling|\s*\([de]\)\s*Exemption|\s*\([de]\)\s*Certification|$)",
                full_text,
            )
            label_match = re.search(
                r"\([cd]\)\s*Labeling(?:\s+requirements)?\.\s*(.*?)(?=\s*\([de]\)\s*(?:Exemption|Certification)|$)",
                full_text,
            )

            uses_summary = uses_match.group(1).strip() if uses_match else full_text
            labeling_summary = label_match.group(1).strip() if label_match else ""
            amendment_note = amend_match.group(1).strip() if amend_match else ""

            rows.append(
                {
                    "part": part_number,
                    "section": section_id,
                    "subpart": subpart,
                    "color_name": color_name,
                    "certification_required": 1 if part_number == "74" else 0,
                    "uses_summary": uses_summary,
                    "labeling_summary": labeling_summary,
                    "has_amendment_notice": 1 if amendment_note else 0,
                    "amendment_note": amendment_note,
                }
            )
    return rows


def load_usda_foundation_json(zip_path: Path) -> list[dict[str, Any]]:
    """Lee la lista FoundationFoods desde el archivo ZIP oficial de USDA."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        json_names = [n for n in zf.namelist() if n.lower().endswith(".json")]
        if not json_names:
            raise RuntimeError(f"No se encontro archivo JSON dentro de {zip_path}")
        with zf.open(json_names[0]) as fh:
            payload = json.load(fh)
    return payload.get("FoundationFoods", [])


def _clean_prop65_name(raw_name: str) -> tuple[str, bool, str]:
    """Normaliza un nombre de fila Prop 65, detectando bajas (Delisted) y notas entre corchetes."""
    collapsed = " ".join(raw_name.split())
    delisted_match = re.search(
        r"\bDelisted\s+([A-Za-z]+\s+\d{1,2},\s+\d{4})(?:\s*\[[^\]]*\])?",
        collapsed,
        flags=re.IGNORECASE,
    )
    is_delisted = bool(delisted_match or "delisted" in collapsed.lower())
    delisted_date = delisted_match.group(1).strip() if delisted_match else ""

    cleaned = re.sub(r"\[[^\]]*\]", "", collapsed)
    cleaned = re.sub(r"\bDelisted\b.*$", "", cleaned, flags=re.IGNORECASE).strip()
    # Solo eliminar letras de nota al pie pegadas al final de subfilas OEHHA (`Adultb`, `... cyanidef`)
    cleaned = re.sub(r"\b(Adult|months|days)b$", r"\1", cleaned)
    cleaned = re.sub(r"(cyanide\)?)f$", r"\1", cleaned, flags=re.IGNORECASE)
    return cleaned.strip(), is_delisted, delisted_date


def _infer_threshold_type(toxicity_types: str) -> str:
    tox = toxicity_types.lower()
    has_cancer = "cancer" in tox
    has_repro = any(tok in tox for tok in ("developmental", "female", "male"))
    if has_cancer and not has_repro:
        return "NSRL"
    if has_repro and not has_cancer:
        return "MADL"
    return "NSRL_or_MADL"


def _normalize_route(qualifier: str) -> str:
    q = qualifier.lower()
    if "oral and inhalation" in q:
        return "oral_and_inhalation"
    if "except inhalation" in q or "non-inhalation" in q:
        return "except_inhalation"
    if "inhalation" in q or "respirable" in q or "airborne" in q or "diameters" in q:
        return "inhalation"
    if "oral" in q:
        return "oral"
    if "dermal" in q:
        return "dermal"
    if "intravenous" in q:
        return "intravenous"
    return "general"


def _infer_subpopulation(child_name: str) -> str:
    lowered = child_name.lower()
    for prefix, subpop in _DEHP_SUBPOP_MAP:
        if prefix in lowered:
            return subpop
    return "general"


def _split_safe_harbor_clauses(raw_val: str) -> list[str]:
    """Divide celdas Prop 65 con multiples umbrales en una linea o multiples renglones."""
    clauses: list[str] = []
    for line in raw_val.splitlines():
        text = " ".join(line.split())
        if not text:
            continue
        # Separa multiples clausulas `num (desc) num (desc)` en la misma linea
        parts = re.split(r"(?<=\))\s+(?=\d[\d.,]*\s*\()", text)
        clauses.extend(p.strip() for p in parts if p.strip())
    return clauses


def _parse_safe_harbor_clause(clause: str) -> tuple[float | None, str, str, str]:
    """Extrae (limit_ug_day, unit, route, qualifier) desde una clausula OEHHA."""
    cleaned = clause.strip()
    fiber_match = re.match(r"^([\d,.]+)\s*fibers/day(?:\s*\(([^)]+)\))?", cleaned, flags=re.IGNORECASE)
    if fiber_match:
        val = float(fiber_match.group(1).replace(",", ""))
        qual = (fiber_match.group(2) or "").strip()
        return val, "fibers/day", _normalize_route(qual), qual

    num_match = re.match(r"^([\d,.]+)[a-f]?(?:\s*(.*))?$", cleaned, flags=re.IGNORECASE)
    if not num_match:
        return None, "unknown", _normalize_route(cleaned), cleaned
    val = float(num_match.group(1).replace(",", ""))
    rest = (num_match.group(2) or "").strip()
    if rest.startswith("(") and rest.endswith(")"):
        qual = rest[1:-1].strip()
    else:
        qual = rest.strip()
    return val, "ug/day", _normalize_route(qual or cleaned), qual


def parse_prop65_csv(csv_path: Path) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Parsea `p65chemicalslist.csv` preservando herencia padre-hijo, bajas y NSRL/MADL."""
    with csv_path.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.reader(fh))

    header_idx = next(
        (
            idx
            for idx, r in enumerate(rows)
            if len(r) >= 6 and r[0].strip() == "Chemical" and "Type of Toxicity" in r[1]
        ),
        None,
    )
    if header_idx is None:
        raise RuntimeError(f"No se encontro encabezado Chemical/Type of Toxicity en {csv_path}")

    chemicals: list[dict[str, Any]] = []
    safe_harbors: list[dict[str, Any]] = []

    parent_name = ""
    parent_tox = ""
    parent_cas = ""

    for raw_row in rows[header_idx + 1 :]:
        padded = [c.rstrip() for c in raw_row[:6]] + [""] * max(0, 6 - len(raw_row))
        raw_name, tox, mech, cas, date_listed, safe_harbor_raw = padded

        if not any(cell.strip() for cell in padded):
            continue
        stripped_name = raw_name.strip()
        # Notas al pie al final del CSV (a..f)
        if re.match(r"^[a-f]\s+(?:Where|Levels|Butyl|Sulfur|Hydrogen)\b", stripped_name):
            break

        tox_clean = " ".join(tox.split())
        mech_clean = " ".join(mech.split())
        cas_clean = " ".join(cas.split())
        date_clean = " ".join(date_listed.split())
        sh_clean = safe_harbor_raw.strip()

        is_child = bool(not tox_clean and not cas_clean and not date_clean)
        cleaned_name, is_delisted, delisted_date = _clean_prop65_name(raw_name)

        if not is_child:
            parent_name = cleaned_name
            parent_tox = tox_clean
            parent_cas = cas_clean
            effective_parent = ""
            effective_tox = tox_clean
            effective_cas = cas_clean
            effective_chem = cleaned_name
            subpop = "general"
        else:
            effective_parent = parent_name
            effective_tox = parent_tox
            effective_cas = parent_cas
            subpop = _infer_subpopulation(cleaned_name)
            # Para subpoblaciones de DEHP (`Adult`, `Infant boys...`), el quimico es el padre
            effective_chem = parent_name if subpop != "general" else cleaned_name

        chemicals.append(
            {
                "raw_name": stripped_name,
                "canonical_name": effective_chem,
                "parent_chemical": effective_parent,
                "toxicity_types": effective_tox,
                "listing_mechanism": mech_clean,
                "cas_no": effective_cas,
                "date_listed": date_clean,
                "safe_harbor_raw": sh_clean,
                "is_delisted": 1 if is_delisted else 0,
                "delisted_date": delisted_date,
            }
        )

        if sh_clean and not is_delisted:
            threshold_type = _infer_threshold_type(effective_tox)
            for clause in _split_safe_harbor_clauses(sh_clean):
                limit_val, unit, route, qualifier = _parse_safe_harbor_clause(clause)
                safe_harbors.append(
                    {
                        "chemical_name": effective_chem,
                        "cas_no": effective_cas,
                        "threshold_type": threshold_type,
                        "limit_ug_day": limit_val,
                        "unit": unit,
                        "route": route,
                        "subpopulation": subpop,
                        "qualifier": qualifier,
                        "raw_text": clause,
                    }
                )

    return chemicals, safe_harbors


def parse_prop65_xlsx(xlsx_path: Path) -> list[dict[str, str]]:
    """Lee la hoja 1 de `Proposition_65_NSRLs_MADLs_nolinks.xlsx` con stdlib (sin openpyxl)."""
    ns_url = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
    ns = {"s": ns_url}
    parsed_rows: list[dict[str, str]] = []

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared: list[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            sroot = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in sroot.findall(".//s:si", ns):
                shared.append("".join(t.text or "" for t in si.iter(f"{{{ns_url}}}t")))

        sheet_root = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
        for idx, row in enumerate(sheet_root.findall(".//s:sheetData/s:row", ns)):
            cells: dict[str, str] = {}
            for cell in row.findall("s:c", ns):
                col = "".join(ch for ch in cell.attrib.get("r", "") if ch.isalpha())
                ctype = cell.attrib.get("t", "")
                if ctype == "inlineStr":
                    val = "".join(t.text or "" for t in cell.iter(f"{{{ns_url}}}t"))
                else:
                    v_el = cell.find("s:v", ns)
                    raw_txt = v_el.text if v_el is not None and v_el.text is not None else ""
                    val = shared[int(raw_txt)] if (ctype == "s" and raw_txt.isdigit()) else raw_txt
                cells[col] = val.strip()

            chem = cells.get("A", "")
            if idx == 0 and chem == "Chemical":
                continue
            if chem:
                parsed_rows.append(
                    {
                        "chemical_name": chem,
                        "nsrl_raw": cells.get("B", ""),
                        "madl_raw": cells.get("C", ""),
                    }
                )
    return parsed_rows


def build_preview_snapshot(
    manifest_path: Path = MANIFEST_PATH,
    snapshot_path: Path = SNAPSHOT_PATH,
) -> dict[str, Any]:
    """Construye atomicamente `snapshot_preview.sqlite` e imprime estadisticas reales."""
    if not manifest_path.exists():
        raise FileNotFoundError(f"Falta {manifest_path}. Ejecuta primero `python scripts/fetch_raw.py`.")

    manifest_raw = manifest_path.read_bytes()
    manifest = json.loads(manifest_raw.decode("utf-8"))
    manifest_sha = hashlib.sha256(manifest_raw).hexdigest()

    ecfr_parts = ("101", "700", "73", "74")
    all_sections: list[dict[str, str]] = []
    part_counts: dict[str, int] = {}
    color_rows: list[dict[str, Any]] = []

    for part in ecfr_parts:
        xml_path = RAW_DIR / f"ecfr_title21_part{part}.xml"
        if not xml_path.exists():
            continue
        secs = parse_ecfr_sections(xml_path, part)
        all_sections.extend(secs)
        part_counts[part] = len(secs)
        if part in ("73", "74"):
            color_rows.extend(parse_ecfr_color_additives(xml_path, part))

    usda_artifact = manifest["datasets"]["usda_fooddata_central_foundation"]["artifacts"][0]
    usda_zip = PROJECT_ROOT / usda_artifact["file"]
    foods = load_usda_foundation_json(usda_zip)

    prop65_csv_path = RAW_DIR / "p65chemicalslist.csv"
    prop65_xlsx_path = RAW_DIR / "Proposition_65_NSRLs_MADLs_nolinks.xlsx"
    prop65_chemicals: list[dict[str, Any]] = []
    prop65_safe_harbors: list[dict[str, Any]] = []
    prop65_xlsx_rows: list[dict[str, str]] = []
    if prop65_csv_path.exists():
        prop65_chemicals, prop65_safe_harbors = parse_prop65_csv(prop65_csv_path)
    if prop65_xlsx_path.exists():
        prop65_xlsx_rows = parse_prop65_xlsx(prop65_xlsx_path)

    snapshot_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_db = snapshot_path.with_suffix(".sqlite.tmp")
    if tmp_db.exists():
        tmp_db.unlink()

    conn = sqlite3.connect(tmp_db)
    try:
        cur = conn.cursor()
        cur.executescript(
            """
            CREATE TABLE _meta (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            CREATE TABLE cfr_sections (
                part TEXT NOT NULL,
                section TEXT NOT NULL,
                heading TEXT NOT NULL,
                full_text TEXT NOT NULL,
                PRIMARY KEY (part, section)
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
            CREATE TABLE prop65_xlsx_safe_harbors (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                chemical_name TEXT NOT NULL,
                nsrl_raw TEXT NOT NULL,
                madl_raw TEXT NOT NULL
            );
            CREATE INDEX idx_cfr_section ON cfr_sections(section);
            CREATE INDEX idx_color_name ON color_additives(color_name);
            CREATE INDEX idx_usda_desc ON usda_foods(description);
            CREATE INDEX idx_p65_chem_name ON prop65_chemicals(canonical_name);
            CREATE INDEX idx_p65_cas ON prop65_chemicals(cas_no);
            CREATE INDEX idx_p65_sh_name ON prop65_safe_harbors(chemical_name);
            """
        )

        ecfr_meta = manifest["datasets"]["ecfr_title21"]["metadata"]
        meta_rows = [
            ("snapshot_built_at_utc", datetime.now(timezone.utc).isoformat()),
            ("ecfr_up_to_date_as_of", ecfr_meta["up_to_date_as_of"]),
            ("ecfr_latest_amended_on", ecfr_meta["latest_amended_on"]),
            ("manifest_sha256", manifest_sha),
            ("cfr_sections_count", str(len(all_sections))),
            ("color_additives_count", str(len(color_rows))),
            ("usda_foods_count", str(len(foods))),
            ("prop65_chemicals_count", str(len(prop65_chemicals))),
            ("prop65_safe_harbors_count", str(len(prop65_safe_harbors))),
        ]
        prop65_meta = manifest["datasets"].get("ca_oehha_prop65")
        if prop65_meta:
            for art in prop65_meta.get("artifacts", []):
                fname = Path(art["file"]).name
                meta_rows.append((f"sha256_{fname}", art["sha256"]))
        cur.executemany("INSERT INTO _meta (key, value) VALUES (?, ?)", meta_rows)

        cur.executemany(
            "INSERT INTO cfr_sections (part, section, heading, full_text) VALUES (?, ?, ?, ?)",
            [(s["part"], s["section"], s["heading"], s["full_text"]) for s in all_sections],
        )
        cur.executemany(
            """
            INSERT INTO color_additives (
                part, section, subpart, color_name, certification_required,
                uses_summary, labeling_summary, has_amendment_notice, amendment_note
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["part"],
                    c["section"],
                    c["subpart"],
                    c["color_name"],
                    c["certification_required"],
                    c["uses_summary"],
                    c["labeling_summary"],
                    c["has_amendment_notice"],
                    c["amendment_note"],
                )
                for c in color_rows
            ],
        )

        food_rows = []
        nutrient_rows = []
        for food in foods:
            fdc_id = int(food["fdcId"])
            cat = (food.get("foodCategory") or {}).get("description", "")
            food_rows.append(
                (
                    fdc_id,
                    food.get("description", ""),
                    food.get("dataType", "Foundation"),
                    cat,
                    food.get("publicationDate", ""),
                )
            )
            seen_nutrients: set[int] = set()
            for fn in food.get("foodNutrients", []):
                nut = fn.get("nutrient") or {}
                nid = nut.get("id")
                if nid is None or int(nid) in seen_nutrients:
                    continue
                seen_nutrients.add(int(nid))
                nutrient_rows.append(
                    (
                        fdc_id,
                        int(nid),
                        nut.get("name", ""),
                        nut.get("unitName", ""),
                        fn.get("amount"),
                    )
                )

        cur.executemany(
            "INSERT INTO usda_foods (fdc_id, description, data_type, food_category, publication_date) VALUES (?, ?, ?, ?, ?)",
            food_rows,
        )
        cur.executemany(
            "INSERT INTO usda_food_nutrients (fdc_id, nutrient_id, nutrient_name, unit_name, amount) VALUES (?, ?, ?, ?, ?)",
            nutrient_rows,
        )
        cur.executemany(
            """
            INSERT INTO prop65_chemicals (
                raw_name, canonical_name, parent_chemical, toxicity_types, listing_mechanism,
                cas_no, date_listed, safe_harbor_raw, is_delisted, delisted_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    p["raw_name"],
                    p["canonical_name"],
                    p["parent_chemical"],
                    p["toxicity_types"],
                    p["listing_mechanism"],
                    p["cas_no"],
                    p["date_listed"],
                    p["safe_harbor_raw"],
                    p["is_delisted"],
                    p["delisted_date"],
                )
                for p in prop65_chemicals
            ],
        )
        cur.executemany(
            """
            INSERT INTO prop65_safe_harbors (
                chemical_name, cas_no, threshold_type, limit_ug_day, unit,
                route, subpopulation, qualifier, raw_text
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    sh["chemical_name"],
                    sh["cas_no"],
                    sh["threshold_type"],
                    sh["limit_ug_day"],
                    sh["unit"],
                    sh["route"],
                    sh["subpopulation"],
                    sh["qualifier"],
                    sh["raw_text"],
                )
                for sh in prop65_safe_harbors
            ],
        )
        cur.executemany(
            "INSERT INTO prop65_xlsx_safe_harbors (chemical_name, nsrl_raw, madl_raw) VALUES (?, ?, ?)",
            [(x["chemical_name"], x["nsrl_raw"], x["madl_raw"]) for x in prop65_xlsx_rows],
        )
        conn.commit()
    finally:
        conn.close()

    tmp_db.replace(snapshot_path)

    stats = {
        "snapshot_path": str(snapshot_path),
        "ecfr_sections_by_part": part_counts,
        "cfr_sections_total": len(all_sections),
        "color_additives_total": len(color_rows),
        "usda_foods": len(food_rows),
        "usda_nutrient_rows": len(nutrient_rows),
        "prop65_chemicals_rows": len(prop65_chemicals),
        "prop65_safe_harbor_rows": len(prop65_safe_harbors),
        "prop65_xlsx_rows": len(prop65_xlsx_rows),
    }
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    return stats


if __name__ == "__main__":
    build_preview_snapshot()
