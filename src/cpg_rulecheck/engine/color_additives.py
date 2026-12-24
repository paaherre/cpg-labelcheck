"""Deterministic 21 CFR Part 73 & Part 74 FDA Color Additives auditor."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from cpg_rulecheck.engine._snapshot import get_snapshot_provenance, open_readonly

# Normalized INCI / common / CI aliases mapped to official eCFR additive titles
_COLOR_ALIASES: dict[str, str] = {
    "red 40": "FD&C Red No. 40",
    "fd&c red no. 40": "FD&C Red No. 40",
    "fd&c red 40": "FD&C Red No. 40",
    "allura red": "FD&C Red No. 40",
    "ci 16035": "FD&C Red No. 40",
    "red 3": "FD&C Red No. 3",
    "fd&c red no. 3": "FD&C Red No. 3",
    "fd&c red 3": "FD&C Red No. 3",
    "erythrosine": "FD&C Red No. 3",
    "ci 45430": "FD&C Red No. 3",
    "yellow 5": "FD&C Yellow No. 5",
    "fd&c yellow no. 5": "FD&C Yellow No. 5",
    "fd&c yellow 5": "FD&C Yellow No. 5",
    "tartrazine": "FD&C Yellow No. 5",
    "ci 19140": "FD&C Yellow No. 5",
    "yellow 6": "FD&C Yellow No. 6",
    "fd&c yellow no. 6": "FD&C Yellow No. 6",
    "fd&c yellow 6": "FD&C Yellow No. 6",
    "sunset yellow": "FD&C Yellow No. 6",
    "ci 15985": "FD&C Yellow No. 6",
    "blue 1": "FD&C Blue No. 1",
    "fd&c blue no. 1": "FD&C Blue No. 1",
    "fd&c blue 1": "FD&C Blue No. 1",
    "brilliant blue": "FD&C Blue No. 1",
    "ci 42090": "FD&C Blue No. 1",
    "blue 2": "FD&C Blue No. 2",
    "fd&c blue no. 2": "FD&C Blue No. 2",
    "green 3": "FD&C Green No. 3",
    "fd&c green no. 3": "FD&C Green No. 3",
    "green 5": "D&C Green No. 5",
    "d&c green no. 5": "D&C Green No. 5",
    "green 8": "D&C Green No. 8",
    "d&c green no. 8": "D&C Green No. 8",
    "pyranine": "D&C Green No. 8",
    "red 6": "D&C Red No. 6",
    "d&c red no. 6": "D&C Red No. 6",
    "red 7": "D&C Red No. 7",
    "d&c red no. 7": "D&C Red No. 7",
    "ci 15850": "D&C Red No. 7",
    "red 33": "D&C Red No. 33",
    "d&c red no. 33": "D&C Red No. 33",
    "ci 17200": "D&C Red No. 33",
    "red 36": "D&C Red No. 36",
    "d&c red no. 36": "D&C Red No. 36",
    "ci 12085": "D&C Red No. 36",
    "orange 5": "D&C Orange No. 5",
    "d&c orange no. 5": "D&C Orange No. 5",
    "ci 45370": "D&C Orange No. 5",
    "violet 2": "D&C Violet No. 2",
    "d&c violet no. 2": "D&C Violet No. 2",
    "ultramarine": "Ultramarines",
    "ultramarines": "Ultramarines",
    "ultramarine blue": "Ultramarine blue",
    "ci 77007": "Ultramarines",
    "carmine": "Carmine",
    "cochineal extract": "Cochineal extract; carmine",
    "ci 75470": "Cochineal extract; carmine",
    "titanium dioxide": "Titanium dioxide",
    "tio2": "Titanium dioxide",
    "ci 77891": "Titanium dioxide",
    "iron oxide": "Iron oxides",
    "iron oxides": "Iron oxides",
    "synthetic iron oxide": "Synthetic iron oxide",
    "ci 77491": "Iron oxides",
    "ci 77492": "Iron oxides",
    "ci 77499": "Iron oxides",
    "henna": "Henna",
    "silver": "Silver",
    "silver nitrate": "Silver nitrate",
    "bismuth citrate": "Bismuth citrate",
    "mica": "Mica",
    "caramel": "Caramel",
    "annatto": "Annatto",
    "annatto extract": "Annatto extract",
    "butterfly pea flower extract": "Butterfly pea flower extract",
    "spirulina extract": "Spirulina extract",
}

# Section-specific caps, anatomical limits, and special declarations verified in eCFR XML
_SECTION_RULES: dict[str, dict[str, Any]] = {
    "73.50": {
        "human_food": False,
        "animal_feed_salt_max_pct": 0.5,
        "note": "Ultramarine blue under 21 CFR 73.50 is authorized ONLY for animal feed salt (<= 0.5%), never human food.",
    },
    "73.575": {
        "human_food": True,
        "food_max_pct": 1.0,
        "disallow_standardized": True,
    },
    "73.100": {
        "human_food": True,
        "disallow_standardized": True,
        "label_declaration": "Must specifically declare 'cochineal extract' or 'carmine' in the ingredient statement (21 CFR 73.100(d)(2)).",
    },
    "73.2087": {
        "eye_area": True,
        "lip_product": True,
        "label_declaration": "Cosmetics not under § 701.3 must prominently declare presence of carmine (21 CFR 73.2087(c)(2)).",
    },
    "73.2110": {
        "scalp_hair_only": True,
        "eye_area": False,
        "lip_product": False,
        "cosmetic_max_pct": 2.0,
    },
    "73.2190": {
        "scalp_hair_only": True,
        "eye_area": False,
        "lip_product": False,
        "note": "Henna is authorized for hair coloring ONLY and is strictly prohibited for eyelashes, eyebrows, or eye area.",
    },
    "73.2500": {
        "nail_polish_only": True,
        "eye_area": False,
        "lip_product": False,
        "cosmetic_max_pct": 1.0,
    },
    "73.2550": {
        "eye_area": True,
        "professional_use_only": True,
        "min_consumer_age": 16,
        "cosmetic_max_pct": 4.0,
    },
    "73.2725": {
        "eye_area": True,
        "externally_applied_only": True,
        "lip_product": False,
        "ingested_cosmetic": False,
    },
    "74.303": {
        "human_food": True,
        "disallow_standardized": True,
        "revocation_warning": "FDA revoked food/ingested drug authorization for FD&C Red No. 3 in 90 FR 4634 (Jan 16, 2025; effective Jan 15, 2027).",
    },
    "74.2208": {
        "externally_applied_only": True,
        "eye_area": False,
        "lip_product": False,
        "cosmetic_max_pct": 0.01,
    },
    "74.2255": {
        "externally_applied_only": False,
        "eye_area": False,
        "lip_product": True,
        "lip_max_pct": 5.0,
        "ingested_cosmetic": True,
    },
    "74.2333": {
        "externally_applied_only": False,
        "eye_area": False,
        "lip_product": True,
        "lip_max_pct": 3.0,
        "ingested_cosmetic": True,
    },
    "74.2336": {
        "externally_applied_only": False,
        "eye_area": False,
        "lip_product": True,
        "lip_max_pct": 3.0,
        "ingested_cosmetic": False,
    },
}


def _resolve_color_rows(color_name: str, db_path: Path | None) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    raw = color_name.strip()
    mapped = _COLOR_ALIASES.get(raw.lower(), raw)
    search_terms = [mapped]
    if mapped == "Ultramarines":
        search_terms.append("Ultramarine blue")
    elif mapped == "Ultramarine blue":
        search_terms.append("Ultramarines")
    elif mapped == "Carmine":
        search_terms.append("Cochineal extract; carmine")
    elif mapped == "Cochineal extract; carmine":
        search_terms.append("Carmine")
    elif mapped == "Iron oxides":
        search_terms.append("Synthetic iron oxide")
    elif mapped == "Synthetic iron oxide":
        search_terms.append("Iron oxides")
    elif mapped == "Annatto":
        search_terms.append("Annatto extract")

    conn, _ = open_readonly(db_path)
    try:
        meta = get_snapshot_provenance(conn)
        rows: list[tuple[Any, ...]] = []
        for term in search_terms:
            rows.extend(
                conn.execute(
                    """
                    SELECT part, section, subpart, color_name, certification_required,
                           uses_summary, labeling_summary, has_amendment_notice, amendment_note
                    FROM color_additives
                    WHERE LOWER(color_name) = LOWER(?)
                    """,
                    (term,),
                ).fetchall()
            )
        if not rows:
            rows = conn.execute(
                """
                SELECT part, section, subpart, color_name, certification_required,
                       uses_summary, labeling_summary, has_amendment_notice, amendment_note
                FROM color_additives
                WHERE LOWER(color_name) LIKE LOWER(?)
                ORDER BY part ASC, section ASC
                """,
                (f"%{mapped}%",),
            ).fetchall()
    finally:
        conn.close()

    dedup: dict[str, dict[str, Any]] = {}
    for r in rows:
        sec = str(r[1])
        if sec not in dedup:
            dedup[sec] = {
                "part": str(r[0]),
                "section": sec,
                "subpart": str(r[2]),
                "color_name": str(r[3]),
                "certification_required": bool(r[4]),
                "uses_summary": str(r[5]),
                "labeling_summary": str(r[6]),
                "has_amendment_notice": bool(r[7]),
                "amendment_note": str(r[8]),
            }
    return list(dedup.values()), meta


def _evaluate_food_color(
    rows: list[dict[str, Any]],
    *,
    color_name: str,
    percentage_by_weight: float | None,
    is_standardized_food: bool,
    is_human_food: bool,
    meta: dict[str, Any],
) -> dict[str, Any]:
    food_rows = [r for r in rows if r["subpart"] == "foods"]
    if not food_rows:
        return {
            "color": color_name,
            "domain": "food",
            "allowed": False,
            "status": "not_authorized_for_food",
            "rule": "21 CFR Parts 73 & 74 Subpart A",
            "reason": f"'{color_name}' has no FDA Subpart A food listing in 21 CFR Part 73/74.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    row = food_rows[0]
    sec = row["section"]
    spec = _SECTION_RULES.get(sec, {})
    uses_lower = row["uses_summary"].lower()

    if is_human_food and spec.get("human_food") is False:
        return {
            "color": row["color_name"],
            "domain": "food",
            "allowed": False,
            "status": "prohibited_in_human_food",
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": spec["note"],
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    max_pct = spec.get("food_max_pct")
    if max_pct is not None and percentage_by_weight is not None and percentage_by_weight > max_pct:
        return {
            "color": row["color_name"],
            "domain": "food",
            "allowed": False,
            "status": "exceeds_max_percentage",
            "max_pct": max_pct,
            "percentage_by_weight": percentage_by_weight,
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} exceeds the {max_pct}% by weight cap in food under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    blocks_std = spec.get("disallow_standardized") or ("standards of identity" in uses_lower)
    if is_standardized_food and blocks_std:
        return {
            "color": row["color_name"],
            "domain": "food",
            "allowed": False,
            "status": "prohibited_in_standardized_food_unless_authorized",
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": "May not be used to color foods with a 21 CFR Section 401 standard of identity unless authorized by the standard.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    warnings: list[str] = []
    if spec.get("label_declaration"):
        warnings.append(spec["label_declaration"])
    is_general_food = any(
        phrase in uses_lower
        for phrase in (
            "foods generally",
            "coloring of foods generally",
            "foods (including dietary supplements) generally",
            "foods generally (including dietary supplements)",
        )
    )
    if not is_general_food and "animal feed" not in uses_lower:
        warnings.append(
            f"Restricted to specific food categories/conditions — verify exact scope under 21 CFR {sec}."
        )
    if spec.get("revocation_warning"):
        warnings.append(spec["revocation_warning"])
    elif row["has_amendment_notice"]:
        warnings.append(row["amendment_note"])

    return {
        "color": row["color_name"],
        "domain": "food",
        "allowed": True,
        "status": "allowed_with_amendment_warning" if warnings else "allowed",
        "max_pct": max_pct,
        "certification_required": row["certification_required"],
        "warnings": warnings,
        "rule": f"21 CFR {sec}",
        "snapshot_sha256": meta.get("manifest_sha256"),
    }


def _evaluate_cosmetic_color(
    rows: list[dict[str, Any]],
    *,
    color_name: str,
    product_category: str,
    percentage_by_weight: float | None,
    is_eye_area: bool,
    is_lip_product: bool,
    is_ingested_cosmetic: bool,
    is_nail_polish: bool,
    is_scalp_hair_only: bool,
    is_professional_use: bool,
    consumer_under_16: bool,
    meta: dict[str, Any],
) -> dict[str, Any]:
    cos_rows = [r for r in rows if r["subpart"] == "cosmetics"]
    if not cos_rows:
        return {
            "color": color_name,
            "domain": "cosmetic",
            "allowed": False,
            "status": "not_authorized_for_cosmetics",
            "rule": "21 CFR Parts 73 & 74 Subpart C",
            "reason": f"'{color_name}' has no FDA Subpart C cosmetic listing in 21 CFR Part 73/74.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    row = cos_rows[0]
    sec = row["section"]
    spec = _SECTION_RULES.get(sec, {})
    uses_lower = row["uses_summary"].lower()

    cat = product_category.strip().lower()
    eye = is_eye_area or ("eye" in cat)
    lip = is_lip_product or ("lip" in cat)
    ingested = is_ingested_cosmetic or any(k in cat for k in ("mouthwash", "dentifrice", "toothpaste", "ingested"))
    nail = is_nail_polish or ("nail" in cat)
    scalp_hair = is_scalp_hair_only or ("hair" in cat or "scalp" in cat)

    if spec.get("nail_polish_only") and not nail:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "restricted_to_nail_polish_only",
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is permitted only in fingernail polish under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    if spec.get("scalp_hair_only") and not scalp_hair:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "restricted_to_hair_only",
            "rule": f"21 CFR {sec}",
            "reason": spec.get("note") or f"{row['color_name']} is restricted to scalp/hair coloring only under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    allows_eye = spec.get("eye_area")
    if allows_eye is None:
        allows_eye = ("area of the eye" in uses_lower) and ("may not be used" not in uses_lower)

    if eye and not allows_eye:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "prohibited_in_eye_area",
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is NOT authorized for use in the area of the eye under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    externally_only = spec.get("externally_applied_only")
    if externally_only is None:
        externally_only = "externally applied cosmetics" in uses_lower and "cosmetics generally" not in uses_lower

    if lip and externally_only and not spec.get("lip_product", False):
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "prohibited_in_lip_products",
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is limited to externally applied cosmetics (excludes lips/mucous membranes) under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    if ingested and externally_only and not spec.get("ingested_cosmetic", False):
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "prohibited_in_ingested_cosmetics",
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is restricted from ingested cosmetics (mouthwash/dentifrices) under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    if spec.get("professional_use_only") and not is_professional_use:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "professional_use_only",
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is restricted to professional-use only eyebrow/eyelash cosmetics.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    min_age = spec.get("min_consumer_age")
    if min_age and consumer_under_16:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "age_restricted",
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} is not intended for persons under age {min_age}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    max_pct = spec.get("lip_max_pct") if (lip and "lip_max_pct" in spec) else spec.get("cosmetic_max_pct")
    if max_pct is not None and percentage_by_weight is not None and percentage_by_weight > max_pct:
        return {
            "color": row["color_name"],
            "domain": "cosmetic",
            "allowed": False,
            "status": "exceeds_max_percentage",
            "max_pct": max_pct,
            "percentage_by_weight": percentage_by_weight,
            "certification_required": row["certification_required"],
            "rule": f"21 CFR {sec}",
            "reason": f"{row['color_name']} exceeds the {max_pct}% weight limit under 21 CFR {sec}.",
            "snapshot_sha256": meta.get("manifest_sha256"),
        }

    warnings: list[str] = []
    if spec.get("label_declaration"):
        warnings.append(spec["label_declaration"])
    if row["has_amendment_notice"]:
        warnings.append(row["amendment_note"])

    return {
        "color": row["color_name"],
        "domain": "cosmetic",
        "allowed": True,
        "status": "allowed_with_labeling_requirements" if warnings else "allowed",
        "max_pct": max_pct,
        "certification_required": row["certification_required"],
        "warnings": warnings,
        "rule": f"21 CFR {sec}",
        "snapshot_sha256": meta.get("manifest_sha256"),
    }


def evaluate_color_additive(
    *,
    color_name: str,
    domain: str = "cosmetic",
    product_category: str = "cosmetic_general",
    percentage_by_weight: float | None = None,
    is_eye_area: bool = False,
    is_lip_product: bool = False,
    is_ingested_cosmetic: bool = False,
    is_nail_polish: bool = False,
    is_scalp_hair_only: bool = False,
    is_professional_use: bool = False,
    consumer_under_16: bool = False,
    is_human_food: bool = True,
    is_standardized_food: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Deterministically evaluate a color additive under 21 CFR Part 73 & Part 74."""
    rows, meta = _resolve_color_rows(color_name, db_path)
    norm_domain = domain.strip().lower()
    if norm_domain in ("food", "foods", "dietary_supplement", "supplement"):
        return _evaluate_food_color(
            rows,
            color_name=color_name,
            percentage_by_weight=percentage_by_weight,
            is_standardized_food=is_standardized_food,
            is_human_food=is_human_food,
            meta=meta,
        )
    return _evaluate_cosmetic_color(
        rows,
        color_name=color_name,
        product_category=product_category,
        percentage_by_weight=percentage_by_weight,
        is_eye_area=is_eye_area,
        is_lip_product=is_lip_product,
        is_ingested_cosmetic=is_ingested_cosmetic,
        is_nail_polish=is_nail_polish,
        is_scalp_hair_only=is_scalp_hair_only,
        is_professional_use=is_professional_use,
        consumer_under_16=consumer_under_16,
        meta=meta,
    )
