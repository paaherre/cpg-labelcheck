"""Descarga oficial en vivo de los 2 primeros datasets para CPG-LabelCheck.

Datasets descargados:
1. eCFR Title 21 (Food and Drugs): Part 101 (Nutrition Labeling / RACC) y Part 700 (Cosmetics).
2. USDA FoodData Central: Archivo bulk oficial de Foundation Foods (JSON ZIP).

Genera `data/raw/manifest.json` con URLs de origen, fechas de vigencia, tamaño y SHA-256.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import httpx

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
MANIFEST_PATH = RAW_DIR / "manifest.json"

ECFR_TITLES_URL = "https://www.ecfr.gov/api/versioner/v1/titles.json"
ECFR_FULL_URL = "https://www.ecfr.gov/api/versioner/v1/full/{date}/title-21.xml"
USDA_DOWNLOADS_PAGE = "https://fdc.nal.usda.gov/download-datasets"


def resolve_ecfr_title21_metadata(client: httpx.Client) -> dict[str, Any]:
    """Consulta titles.json en eCFR para obtener la fecha vigente real del Title 21."""
    resp = client.get(ECFR_TITLES_URL, headers={"Accept-Encoding": "gzip"})
    resp.raise_for_status()
    for title in resp.json().get("titles", []):
        if title.get("number") == 21:
            return {
                "up_to_date_as_of": title["up_to_date_as_of"],
                "latest_amended_on": title["latest_amended_on"],
                "name": title["name"],
            }
    raise RuntimeError("Title 21 no encontrado en eCFR titles.json")


def resolve_usda_foundation_zip_url(client: httpx.Client) -> str:
    """Extrae desde USDA FoodData Central la URL oficial mas reciente de Foundation Foods JSON."""
    resp = client.get(USDA_DOWNLOADS_PAGE)
    resp.raise_for_status()
    matches = re.findall(
        r'href=["\']([^"\']*FoodData_Central_foundation_food_json_[^"\']+\.zip)["\']',
        resp.text,
        re.IGNORECASE,
    )
    if not matches:
        matches = re.findall(
            r'(/fdc-datasets/FoodData_Central_foundation_food_json_[^\s"\'<>]+\.zip)',
            resp.text,
            re.IGNORECASE,
        )
    if not matches:
        raise RuntimeError("No se encontro el enlace oficial de Foundation Foods JSON ZIP en USDA.")
    return urljoin(USDA_DOWNLOADS_PAGE, matches[0])


def download_and_hash(
    client: httpx.Client,
    url: str,
    dest_path: Path,
    params: dict[str, str] | None = None,
    headers: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Descarga un recurso por HTTP de forma atomica y devuelve metadatos con SHA-256."""
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = dest_path.with_suffix(dest_path.suffix + ".tmp")

    req_headers = {"User-Agent": "CPG-LabelCheck/0.1 (deterministic-compliance)"}
    if headers:
        req_headers.update(headers)

    digest = hashlib.sha256()
    total_bytes = 0
    with client.stream("GET", url, params=params, headers=req_headers) as resp:
        resp.raise_for_status()
        final_url = str(resp.url)
        status_code = resp.status_code
        content_type = resp.headers.get("content-type", "")
        with tmp_path.open("wb") as fh:
            for chunk in resp.iter_bytes(chunk_size=65536):
                fh.write(chunk)
                digest.update(chunk)
                total_bytes += len(chunk)

    tmp_path.replace(dest_path)
    return {
        "file": str(dest_path.relative_to(PROJECT_ROOT)).replace("\\", "/"),
        "source_url": final_url,
        "http_status": status_code,
        "content_type": content_type,
        "bytes": total_bytes,
        "sha256": digest.hexdigest(),
    }


def fetch_all() -> dict[str, Any]:
    """Ejecuta la descarga de los datasets oficiales y guarda manifest.json."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc).isoformat()

    with httpx.Client(follow_redirects=True, timeout=60.0) as client:
        print("[1/3] Consultando fecha vigente oficial de eCFR Title 21...")
        ecfr_meta = resolve_ecfr_title21_metadata(client)
        ecfr_date = ecfr_meta["up_to_date_as_of"]
        print(f"      -> Title 21 vigente al {ecfr_date} (ultima enmienda: {ecfr_meta['latest_amended_on']})")

        ecfr_url = ECFR_FULL_URL.format(date=ecfr_date)
        print("[2/3] Descargando eCFR Title 21 Part 101 (Alimentos/Etiquetado) y Part 700 (Cosmeticos)...")
        part101_info = download_and_hash(
            client,
            ecfr_url,
            RAW_DIR / "ecfr_title21_part101.xml",
            params={"part": "101"},
            headers={"Accept-Encoding": "gzip"},
        )
        print(f"      -> Part 101 OK ({part101_info['bytes']:,} bytes | sha256: {part101_info['sha256'][:12]}...)")

        part700_info = download_and_hash(
            client,
            ecfr_url,
            RAW_DIR / "ecfr_title21_part700.xml",
            params={"part": "700"},
            headers={"Accept-Encoding": "gzip"},
        )
        print(f"      -> Part 700 OK ({part700_info['bytes']:,} bytes | sha256: {part700_info['sha256'][:12]}...)")

        print("[3/3] Resolviendo y descargando USDA FoodData Central (Foundation Foods JSON ZIP)...")
        usda_url = resolve_usda_foundation_zip_url(client)
        usda_filename = Path(usda_url).name
        usda_info = download_and_hash(client, usda_url, RAW_DIR / usda_filename)
        print(f"      -> USDA OK: {usda_filename} ({usda_info['bytes']:,} bytes | sha256: {usda_info['sha256'][:12]}...)")

    manifest = {
        "project": "CPG-LabelCheck",
        "downloaded_at_utc": started_at,
        "datasets": {
            "ecfr_title21": {
                "metadata": ecfr_meta,
                "artifacts": [part101_info, part700_info],
            },
            "usda_fooddata_central_foundation": {
                "license": "CC0 / Public Domain (USDA NAL)",
                "artifacts": [usda_info],
            },
        },
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nManifest guardado en: {MANIFEST_PATH}")
    return manifest


if __name__ == "__main__":
    fetch_all()
