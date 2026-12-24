"""Descarga oficial en vivo y registro SHA-256 de datasets para CPG-RuleCheck.

Datasets descargados por HTTP oficial:
1. eCFR Title 21 (Food and Drugs): Parts 101 (Nutrition/RACC), 700 (Cosmetics),
   73 (Color Additives Exempt from Certification) y 74 (Color Additives Subject to Certification).
2. USDA FoodData Central: Archivo bulk oficial de Foundation Foods (JSON ZIP).

Datasets por descarga manual asistida (protegidos contra bots / WAF en origen):
3. California OEHHA Proposition 65: `p65chemicalslist.csv` y `Proposition_65_NSRLs_MADLs_nolinks.xlsx`.

Genera `data/raw/manifest.json` con URLs de origen, fechas de vigencia, tamaño y SHA-256.
"""

from __future__ import annotations

import argparse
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
PROP65_LIST_URL = "https://oehha.ca.gov/proposition-65/proposition-65-list"
PROP65_SAFE_HARBOR_URL = (
    "https://oehha.ca.gov/proposition-65/general-info/"
    "proposition-65-no-significant-risk-levels-nsrls-and-maximum-allowable-dose-levels-madls"
)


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

    req_headers = {"User-Agent": "CPG-RuleCheck/0.1 (deterministic-compliance)"}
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


def hash_local_artifact(
    file_path: Path,
    source_url: str,
    *,
    notes: str = "",
    root: Path = PROJECT_ROOT,
) -> dict[str, Any]:
    """Calcula tamaño y SHA-256 de un archivo oficial descargado manualmente."""
    digest = hashlib.sha256()
    total_bytes = 0
    with file_path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
            total_bytes += len(chunk)
    try:
        rel_path = str(file_path.resolve().relative_to(root.resolve())).replace("\\", "/")
    except ValueError:
        rel_path = file_path.name
    return {
        "file": rel_path,
        "source_url": source_url,
        "acquisition": "manual_browser_download",
        "bytes": total_bytes,
        "sha256": digest.hexdigest(),
        "notes": notes,
    }


def collect_manual_prop65_artifacts(raw_dir: Path = RAW_DIR) -> list[dict[str, Any]]:
    """Registra los archivos oficiales de California OEHHA Prop 65 presentes en data/raw/."""
    candidates = [
        (
            raw_dir / "p65chemicalslist.csv",
            PROP65_LIST_URL,
            "OEHHA official Proposition 65 Chemical List CSV",
        ),
        (
            raw_dir / "Proposition_65_NSRLs_MADLs_nolinks.xlsx",
            PROP65_SAFE_HARBOR_URL,
            "OEHHA official NSRL and MADL Safe Harbor Excel export (without links)",
        ),
    ]
    artifacts: list[dict[str, Any]] = []
    for path, url, notes in candidates:
        if path.exists():
            artifacts.append(hash_local_artifact(path, url, notes=notes))
    return artifacts


def fetch_all(*, skip_network: bool = False) -> dict[str, Any]:
    """Ejecuta la descarga de datasets oficiales, registra archivos manuales y guarda manifest.json."""
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    started_at = datetime.now(timezone.utc).isoformat()

    existing_manifest: dict[str, Any] = {}
    if MANIFEST_PATH.exists():
        existing_manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))

    if skip_network:
        datasets = dict(existing_manifest.get("datasets", {}))
    else:
        with httpx.Client(follow_redirects=True, timeout=60.0) as client:
            print("[1/4] Consultando fecha vigente oficial de eCFR Title 21...")
            ecfr_meta = resolve_ecfr_title21_metadata(client)
            ecfr_date = ecfr_meta["up_to_date_as_of"]
            print(f"      -> Title 21 vigente al {ecfr_date} (ultima enmienda: {ecfr_meta['latest_amended_on']})")

            ecfr_url = ECFR_FULL_URL.format(date=ecfr_date)
            print("[2/4] Descargando eCFR Title 21 Parts 101, 700, 73 y 74...")
            ecfr_artifacts = []
            for part_num, label in [
                ("101", "Alimentos/Etiquetado"),
                ("700", "Cosmeticos"),
                ("73", "Colorantes Exentos"),
                ("74", "Colorantes Certificados"),
            ]:
                info = download_and_hash(
                    client,
                    ecfr_url,
                    RAW_DIR / f"ecfr_title21_part{part_num}.xml",
                    params={"part": part_num},
                    headers={"Accept-Encoding": "gzip"},
                )
                ecfr_artifacts.append(info)
                print(
                    f"      -> Part {part_num} ({label}) OK "
                    f"({info['bytes']:,} bytes | sha256: {info['sha256'][:12]}...)"
                )

            print("[3/4] Resolviendo y descargando USDA FoodData Central (Foundation Foods JSON ZIP)...")
            usda_url = resolve_usda_foundation_zip_url(client)
            usda_filename = Path(usda_url).name
            usda_info = download_and_hash(client, usda_url, RAW_DIR / usda_filename)
            print(f"      -> USDA OK: {usda_filename} ({usda_info['bytes']:,} bytes | sha256: {usda_info['sha256'][:12]}...)")

        datasets = {
            "ecfr_title21": {
                "metadata": ecfr_meta,
                "artifacts": ecfr_artifacts,
            },
            "usda_fooddata_central_foundation": {
                "license": "CC0 / Public Domain (USDA NAL)",
                "artifacts": [usda_info],
            },
        }

    print("[4/4] Verificando archivos manuales de California OEHHA Prop 65 en data/raw/...")
    prop65_artifacts = collect_manual_prop65_artifacts(RAW_DIR)
    if prop65_artifacts:
        datasets["ca_oehha_prop65"] = {
            "authority": "California OEHHA (27 CCR §§ 25705, 25709, 25805)",
            "artifacts": prop65_artifacts,
        }
        for art in prop65_artifacts:
            print(f"      -> Manual OK: {art['file']} ({art['bytes']:,} bytes | sha256: {art['sha256'][:12]}...)")
    else:
        print("      -> Sin archivos manuales Prop 65 en data/raw/ (omitido).")

    manifest = {
        "project": "CPG-RuleCheck",
        "downloaded_at_utc": started_at,
        "datasets": datasets,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nManifest guardado en: {MANIFEST_PATH}")
    return manifest


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Descarga y registro SHA-256 de fuentes oficiales CPG-RuleCheck.")
    parser.add_argument(
        "--skip-network",
        action="store_true",
        help="Re-hashea datasets manuales locales en manifest.json sin consultar la red.",
    )
    args = parser.parse_args()
    fetch_all(skip_network=args.skip_network)
