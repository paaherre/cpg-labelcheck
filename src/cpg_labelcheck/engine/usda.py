"""Read-only USDA FoodData Central snapshot lookup and FDA per-serving nutrition calculator."""

from __future__ import annotations

import sqlite3
from decimal import Decimal
from pathlib import Path
from typing import Any

from cpg_labelcheck.engine.fda_rounding import compute_nutrition_facts, to_decimal

DEFAULT_SNAPSHOT_PATH = Path(__file__).resolve().parents[3] / "data" / "snapshot_preview.sqlite"

# Priority order of USDA nutrient IDs per canonical Nutrition Facts key (per 100 g)
USDA_NUTRIENT_PRIORITIES: dict[str, tuple[int, ...]] = {
    "calories": (1008, 2047, 2048),
    "total_fat_g": (1004, 1085),
    "saturated_fat_g": (1258,),
    "trans_fat_g": (1257,),
    "cholesterol_mg": (1253,),
    "sodium_mg": (1093,),
    "total_carbohydrate_g": (1005,),
    "dietary_fiber_g": (1079, 2033),
    "total_sugars_g": (1063, 2000),
    "protein_g": (1003,),
    "vitamin_d_mcg": (1114,),
    "calcium_mg": (1087,),
    "iron_mg": (1089,),
    "potassium_mg": (1092,),
}


def _open_readonly(db_path: Path) -> sqlite3.Connection:
    if not db_path.exists():
        raise FileNotFoundError(
            f"SQLite snapshot not found at {db_path}. Run `python scripts/normalize_preview.py` first."
        )
    uri = f"{db_path.resolve().as_uri()}?mode=ro"
    return sqlite3.connect(uri, uri=True)


def get_food_per_100g(fdc_id: int, db_path: Path | None = None) -> dict[str, Any]:
    """Fetch food metadata and canonical per-100g nutrient amounts from the read-only snapshot."""
    target_db = db_path or DEFAULT_SNAPSHOT_PATH
    conn = _open_readonly(target_db)
    try:
        food_row = conn.execute(
            "SELECT fdc_id, description, food_category FROM usda_foods WHERE fdc_id = ?",
            (int(fdc_id),),
        ).fetchone()
        if food_row is None:
            raise KeyError(f"USDA fdc_id={fdc_id} not found in snapshot {target_db}")

        rows = conn.execute(
            "SELECT nutrient_id, amount FROM usda_food_nutrients WHERE fdc_id = ?",
            (int(fdc_id),),
        ).fetchall()
    finally:
        conn.close()

    by_id: dict[int, Decimal] = {
        int(nid): to_decimal(amt) for nid, amt in rows if amt is not None
    }

    per_100g: dict[str, Decimal] = {}
    for canonical_key, id_priority in USDA_NUTRIENT_PRIORITIES.items():
        val = Decimal("0")
        for nid in id_priority:
            if nid in by_id:
                val = by_id[nid]
                break
        per_100g[canonical_key] = val

    # Fallback to Atwater General (4*P + 9*F + 4*C) only if USDA lacks Energy rows
    if not any(nid in by_id for nid in USDA_NUTRIENT_PRIORITIES["calories"]):
        per_100g["calories"] = (
            per_100g["protein_g"] * Decimal("4")
            + per_100g["total_fat_g"] * Decimal("9")
            + per_100g["total_carbohydrate_g"] * Decimal("4")
        )

    return {
        "fdc_id": int(food_row[0]),
        "description": food_row[1],
        "food_category": food_row[2],
        "per_100g": per_100g,
    }


def compute_usda_nutrition_facts(
    items: list[dict[str, Any]],
    *,
    added_sugars_g: float | int = 0,
    dv_basis: str = "declared",
    db_path: Path | None = None,
) -> dict[str, Any]:
    """Scale one or more USDA foods by grams, sum raw totals, and apply FDA §101.9 rounding."""
    if not items:
        raise ValueError("At least one USDA food item is required")

    totals: dict[str, Decimal] = {k: Decimal("0") for k in USDA_NUTRIENT_PRIORITIES}
    totals["added_sugars_g"] = to_decimal(added_sugars_g)
    total_grams = Decimal("0")
    sources: list[dict[str, Any]] = []

    for item in items:
        fdc_id = int(item["fdc_id"])
        grams = to_decimal(item["grams"])
        if grams <= 0:
            raise ValueError(f"Serving grams must be positive, got {grams}")
        food = get_food_per_100g(fdc_id, db_path=db_path)
        scale = grams / Decimal("100")
        for key in USDA_NUTRIENT_PRIORITIES:
            totals[key] += food["per_100g"][key] * scale
        total_grams += grams
        sources.append(
            {
                "fdc_id": fdc_id,
                "description": food["description"],
                "grams": float(grams),
            }
        )

    panel = compute_nutrition_facts(totals, dv_basis=dv_basis)
    panel["serving_weight_g"] = float(total_grams)
    panel["sources"] = sources
    return panel
