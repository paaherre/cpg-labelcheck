"""Construye un snapshot SQLite local a partir de los archivos crudos descargados.

Valida e indexa:
- Secciones XML de 21 CFR Part 101 y Part 700 (`cfr_sections`)
- Alimentos y nutrientes por 100g de USDA Foundation Foods (`usda_foods`, `usda_food_nutrients`)
"""

from __future__ import annotations

import hashlib
import json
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


def load_usda_foundation_json(zip_path: Path) -> list[dict[str, Any]]:
    """Lee la lista FoundationFoods desde el archivo ZIP oficial de USDA."""
    with zipfile.ZipFile(zip_path, "r") as zf:
        json_names = [n for n in zf.namelist() if n.lower().endswith(".json")]
        if not json_names:
            raise RuntimeError(f"No se encontro archivo JSON dentro de {zip_path}")
        with zf.open(json_names[0]) as fh:
            payload = json.load(fh)
    return payload.get("FoundationFoods", [])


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

    part101_sections = parse_ecfr_sections(RAW_DIR / "ecfr_title21_part101.xml", "101")
    part700_sections = parse_ecfr_sections(RAW_DIR / "ecfr_title21_part700.xml", "700")
    all_sections = part101_sections + part700_sections

    usda_artifact = manifest["datasets"]["usda_fooddata_central_foundation"]["artifacts"][0]
    usda_zip = PROJECT_ROOT / usda_artifact["file"]
    foods = load_usda_foundation_json(usda_zip)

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
            CREATE INDEX idx_cfr_section ON cfr_sections(section);
            CREATE INDEX idx_usda_desc ON usda_foods(description);
            """
        )

        ecfr_meta = manifest["datasets"]["ecfr_title21"]["metadata"]
        meta_rows = [
            ("snapshot_built_at_utc", datetime.now(timezone.utc).isoformat()),
            ("ecfr_up_to_date_as_of", ecfr_meta["up_to_date_as_of"]),
            ("ecfr_latest_amended_on", ecfr_meta["latest_amended_on"]),
            ("manifest_sha256", manifest_sha),
            ("cfr_sections_count", str(len(all_sections))),
            ("usda_foods_count", str(len(foods))),
        ]
        cur.executemany("INSERT INTO _meta (key, value) VALUES (?, ?)", meta_rows)

        cur.executemany(
            "INSERT INTO cfr_sections (part, section, heading, full_text) VALUES (?, ?, ?, ?)",
            [(s["part"], s["section"], s["heading"], s["full_text"]) for s in all_sections],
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
        conn.commit()
    finally:
        conn.close()

    tmp_db.replace(snapshot_path)

    stats = {
        "snapshot_path": str(snapshot_path),
        "ecfr_part101_sections": len(part101_sections),
        "ecfr_part700_sections": len(part700_sections),
        "usda_foods": len(food_rows),
        "usda_nutrient_rows": len(nutrient_rows),
        "sample_sections": [s["heading"] for s in part101_sections if "101.9" in s["section"] or "101.12" in s["section"]]
        + [s["heading"] for s in part700_sections[:3]],
        "sample_foods": [r[1] for r in food_rows[:5]],
    }
    print(json.dumps(stats, indent=2, ensure_ascii=False))
    return stats


if __name__ == "__main__":
    build_preview_snapshot()
