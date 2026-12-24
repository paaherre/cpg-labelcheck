"""Command-line interface for deterministic SKU, Prop 65, and color additive audits."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Sequence

from cpg_rulecheck.engine.allergens import evaluate_allergens
from cpg_rulecheck.engine.auditor import audit_sku, render_audit_markdown
from cpg_rulecheck.engine.color_additives import evaluate_color_additive
from cpg_rulecheck.engine.prop65 import evaluate_prop65_exposure
from cpg_rulecheck.engine.supplements import evaluate_supplement_facts


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cpg-rulecheck",
        description="CPG-RuleCheck deterministic US FDA/USDA/Prop 65 compliance CLI (0% LLMs).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_audit = sub.add_parser("audit", help="Run full multi-rule audit on a food or cosmetic SKU JSON file.")
    p_audit.add_argument("sku_file", type=Path, help="Path to SKU JSON payload.")
    p_audit.add_argument("--markdown", action="store_true", help="Print Markdown report instead of JSON.")
    p_audit.add_argument("--out", type=Path, default=None, help="Optional file path to write Markdown/JSON output.")
    p_audit.add_argument("--db", type=Path, default=None, help="Optional custom SQLite snapshot path.")

    p_p65 = sub.add_parser("prop65", help="Evaluate California OEHHA Prop 65 exposure against NSRL/MADL.")
    p_p65.add_argument("--chemical", required=True, help="Chemical name or alias (e.g. Lead, Cadmium, DEHP).")
    p_p65.add_argument("--cas", default=None, help="Optional CAS Registry Number.")
    p_p65.add_argument("--ppm", type=float, default=None, help="Measured concentration in ppm (ug/g).")
    p_p65.add_argument("--ppb", type=float, default=None, help="Measured concentration in ppb (ng/g).")
    p_p65.add_argument("--daily-g", type=float, default=None, help="Daily product intake/exposure in grams.")
    p_p65.add_argument("--ug-day", type=float, default=None, help="Direct daily exposure in ug/day.")
    p_p65.add_argument("--route", default="oral", help="Exposure route: oral, inhalation, dermal, intravenous.")
    p_p65.add_argument("--form", default="food", help="Product form: food, beverage, supplement, aerosol_spray, dermal_solid.")
    p_p65.add_argument("--subpop", default="adult", help="Subpopulation: adult, infant_boys_29d_24m, neonatal_0_28d.")
    p_p65.add_argument("--airborne", action="store_true", help="Set when TiO2 is airborne unbound respirable particles.")
    p_p65.add_argument("--db", type=Path, default=None, help="Optional custom SQLite snapshot path.")

    p_col = sub.add_parser("color", help="Evaluate FDA 21 CFR Part 73/74 color additive restrictions.")
    p_col.add_argument("--name", required=True, help="Color name or CI number (e.g. 'Red 40', 'Ultramarine blue').")
    p_col.add_argument("--domain", default="cosmetic", choices=["food", "cosmetic"], help="Target domain.")
    p_col.add_argument("--category", default="cosmetic_general", help="Cosmetic category (e.g. eye_area, lip_product, nail_polish).")
    p_col.add_argument("--pct", type=float, default=None, help="Percentage by weight in finished product.")
    p_col.add_argument("--eye-area", action="store_true", help="Product intended for use in the area of the eye.")
    p_col.add_argument("--lip", action="store_true", help="Product intended for cosmetic lip application.")
    p_col.add_argument("--pro-use", action="store_true", help="Professional-use only cosmetic.")
    p_col.add_argument("--standardized-food", action="store_true", help="Food has a 21 CFR §401 standard of identity.")
    p_col.add_argument("--db", type=Path, default=None, help="Optional custom SQLite snapshot path.")

    p_alg = sub.add_parser("allergens", help="Audit food ingredients for FDA Big 9 allergens (FALCPA / FASTER Act).")
    p_alg.add_argument("--ingredients", required=True, help="Comma-separated ingredient list string.")
    p_alg.add_argument("--contains", default=None, help="Optional 'Contains: ...' statement on label.")
    p_alg.add_argument("--advisory", default=None, help="Optional precautionary statement (e.g. 'May contain...').")

    p_sup = sub.add_parser("supplement", help="Evaluate a Dietary Supplement JSON against 21 CFR §101.36.")
    p_sup.add_argument("supplement_file", type=Path, help="Path to Supplement Facts JSON input.")

    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "audit":
        payload = json.loads(args.sku_file.read_text(encoding="utf-8"))
        result = audit_sku(payload, db_path=args.db)
        text = render_audit_markdown(result) if args.markdown else json.dumps(result, indent=2, ensure_ascii=False)
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(text, encoding="utf-8")
        print(text)
        return 0

    if args.command == "prop65":
        result = evaluate_prop65_exposure(
            chemical=args.chemical,
            cas_no=args.cas,
            ppm=args.ppm,
            ppb=args.ppb,
            daily_intake_g=args.daily_g,
            exposure_ug_day=args.ug_day,
            route=args.route,
            product_form=args.form,
            subpopulation=args.subpop,
            airborne_unbound_respirable=args.airborne,
            db_path=args.db,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    if args.command == "color":
        result = evaluate_color_additive(
            color_name=args.name,
            domain=args.domain,
            product_category=args.category,
            percentage_by_weight=args.pct,
            is_eye_area=args.eye_area,
            is_lip_product=args.lip,
            is_professional_use=args.pro_use,
            is_standardized_food=args.standardized_food,
            db_path=args.db,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    if args.command == "allergens":
        result = evaluate_allergens(
            ingredients=args.ingredients,
            contains_statement=args.contains,
            advisory_statement=args.advisory,
        )
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    if args.command == "supplement":
        payload = json.loads(args.supplement_file.read_text(encoding="utf-8"))
        result = evaluate_supplement_facts(**payload)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0

    return 1


if __name__ == "__main__":
    sys.exit(main())
