"""Deterministic 21 CFR Part 700 prohibited and restricted cosmetic ingredient rules."""

from __future__ import annotations

from typing import Any

# Normalized ingredient aliases mapped to canonical Part 700 identifiers
_INGREDIENT_ALIASES: dict[str, str] = {
    "bithionol": "bithionol",
    "mercury": "mercury",
    "mercury_compound": "mercury",
    "mercury_compounds": "mercury",
    "thimerosal": "mercury",
    "phenylmercuric_acetate": "mercury",
    "vinyl_chloride": "vinyl_chloride",
    "chloroethene": "vinyl_chloride",
    "tribromsalan": "halogenated_salicylanilides",
    "tbs": "halogenated_salicylanilides",
    "dibromsalan": "halogenated_salicylanilides",
    "dbs": "halogenated_salicylanilides",
    "metabromsalan": "halogenated_salicylanilides",
    "mbs": "halogenated_salicylanilides",
    "tetrachlorosalicylanilide": "halogenated_salicylanilides",
    "tcsa": "halogenated_salicylanilides",
    "halogenated_salicylanilides": "halogenated_salicylanilides",
    "zirconium": "zirconium",
    "zirconium_complex": "zirconium",
    "zirconium_complexes": "zirconium",
    "aluminum_zirconium": "zirconium",
    "chloroform": "chloroform",
    "methylene_chloride": "methylene_chloride",
    "dichloromethane": "methylene_chloride",
    "cfc": "chlorofluorocarbons",
    "chlorofluorocarbon": "chlorofluorocarbons",
    "chlorofluorocarbons": "chlorofluorocarbons",
    "cattle_material": "cattle_materials",
    "cattle_materials": "cattle_materials",
    "tallow": "cattle_materials",
    "bovine": "cattle_materials",
    "sunscreen": "sunscreen_claim",
}


def _normalize_key(raw: str) -> str:
    return raw.strip().lower().replace("-", "_").replace(" ", "_")


def evaluate_cosmetic_ingredient(
    *,
    ingredient: str,
    product_type: str = "general",
    is_aerosol: bool = False,
    ppm: float | None = None,
    no_safe_substitute: bool = True,
    is_residual_solvent: bool = False,
    cattle_material_type: str | None = None,
    insoluble_impurities_pct: float | None = None,
    bse_designated_country: bool = False,
    has_cosmetic_benefit_qualifier: bool = False,
    compare_facial_and_eye: bool = False,
) -> dict[str, Any]:
    """Evaluate a cosmetic formulation or ingredient against 21 CFR Part 700."""
    canonical = _INGREDIENT_ALIASES.get(_normalize_key(ingredient), _normalize_key(ingredient))
    ptype = _normalize_key(product_type)

    if canonical == "bithionol":
        return {
            "allowed": False,
            "status": "adulterated",
            "rule": "21 CFR 700.11",
            "reason": "Bithionol is a deleterious substance prohibited in all cosmetics.",
        }

    if canonical == "mercury":
        if compare_facial_and_eye:
            allowed_eye = (ppm is not None and ppm <= 65 and no_safe_substitute)
            return {
                "facial_cream_allowed": False,
                "eye_area_conditional": allowed_eye,
                "eye_max_ppm": 65,
                "rule": "21 CFR 700.13",
            }
        if ptype in ("skin_bleaching", "facial_cream", "facial", "beauty"):
            return {
                "allowed": False,
                "status": "misbranded_or_unapproved_drug",
                "rule": "21 CFR 700.13(d)(1)",
                "reason": "Mercury in skin-bleaching, beauty, or facial preparations is prohibited.",
            }
        if ptype in ("eye_area", "eye", "mascara", "eyeliner"):
            if ppm is None:
                raise ValueError("ppm is required to evaluate mercury in eye-area cosmetics")
            allowed = ppm <= 65 and no_safe_substitute
            return {
                "allowed": allowed,
                "eye_max_ppm": 65,
                "rule": "21 CFR 700.13(d)(2)(ii)",
                "reason": (
                    "Permitted <= 65 ppm as preservative in eye-area cosmetics when no safe substitute exists."
                    if allowed
                    else "Exceeds 65 ppm mercury limit or safe nonmercurial substitute is available."
                ),
            }
        # General cosmetic: only unavoidable GMP trace < 1 ppm allowed
        if ppm is None:
            raise ValueError("ppm is required to evaluate mercury in general cosmetics")
        allowed = ppm < 1.0
        return {
            "allowed": allowed,
            "max_trace_ppm": 1,
            "rule": "21 CFR 700.13(d)(2)(i)",
            "reason": (
                "Permitted only as unavoidable GMP trace < 1 ppm."
                if allowed
                else "Mercury >= 1 ppm in non-eye cosmetic renders the product adulterated."
            ),
        }

    if canonical == "vinyl_chloride":
        allowed = not is_aerosol
        return {
            "allowed": allowed,
            "status": "compliant" if allowed else "adulterated",
            "rule": "21 CFR 700.14",
            "reason": (
                "Prohibited as an ingredient or propellant in cosmetic aerosol products."
                if not allowed
                else "21 CFR 700.14 applies to cosmetic aerosol products."
            ),
        }

    if canonical == "halogenated_salicylanilides":
        return {
            "allowed": False,
            "status": "adulterated",
            "rule": "21 CFR 700.15",
            "reason": "Halogenated salicylanilides (TBS, DBS, MBS, TCSA) are prohibited at any level.",
        }

    if canonical == "zirconium":
        allowed = not is_aerosol
        return {
            "allowed": allowed,
            "status": "compliant_with_700_16" if allowed else "adulterated",
            "rule": "21 CFR 700.16",
            "reason": (
                "Zirconium complexes are prohibited in aerosol cosmetic products."
                if not allowed
                else "Non-aerosol cosmetics (e.g., solid sticks) are not prohibited by 21 CFR 700.16."
            ),
        }

    if canonical == "chloroform":
        allowed = is_residual_solvent
        return {
            "allowed": allowed,
            "status": "exempt_residual_trace" if allowed else "adulterated",
            "rule": "21 CFR 700.18",
            "reason": (
                "Residual amounts from processing solvent or synthesis byproduct are not considered an ingredient."
                if allowed
                else "Chloroform added as a cosmetic ingredient is prohibited."
            ),
        }

    if canonical == "methylene_chloride":
        return {
            "allowed": False,
            "status": "adulterated",
            "rule": "21 CFR 700.19",
            "reason": "Methylene chloride is prohibited as an ingredient in cosmetic products.",
        }

    if canonical == "chlorofluorocarbons":
        allowed = not is_aerosol
        return {
            "allowed": allowed,
            "status": "compliant" if allowed else "prohibited",
            "rule": "21 CFR 700.23",
            "reason": "Chlorofluorocarbon propellants in self-pressurized cosmetic containers are prohibited.",
        }

    if canonical == "cattle_materials":
        cmat = _normalize_key(cattle_material_type or "prohibited_cattle_material")
        if bse_designated_country:
            return {
                "allowed": True,
                "recordkeeping_years": 2,
                "rule": "21 CFR 700.27(a)(1)(ii)",
                "reason": "Inspected and passed cattle material from an FDA-designated country is permitted.",
            }
        if cmat in ("tallow_derivative", "tallow_derivatives", "gelatin", "hides", "hide_derived", "milk", "milk_products"):
            return {
                "allowed": True,
                "recordkeeping_years": 2,
                "rule": "21 CFR 700.27(a)(1)(i)",
                "reason": f"{cmat} is excluded from prohibited cattle materials (2-year recordkeeping applies).",
            }
        if cmat == "tallow":
            if insoluble_impurities_pct is None:
                raise ValueError("insoluble_impurities_pct is required when evaluating tallow")
            allowed = insoluble_impurities_pct <= 0.15
            return {
                "allowed": allowed,
                "max_insoluble_impurities_pct": 0.15,
                "recordkeeping_years": 2,
                "rule": "21 CFR 700.27(a)(1)(i) & (a)(6)",
                "reason": (
                    "Tallow with <= 0.15% insoluble impurities is permitted with recordkeeping."
                    if allowed
                    else "Tallow exceeding 0.15% insoluble impurities from prohibited tissues is adulterated."
                ),
            }
        return {
            "allowed": False,
            "status": "adulterated",
            "rule": "21 CFR 700.27",
            "reason": f"Prohibited cattle material ({cmat}) renders the cosmetic adulterated.",
        }

    if canonical == "sunscreen_claim":
        return {
            "compliant_as_cosmetic_only": has_cosmetic_benefit_qualifier,
            "regulated_as": "cosmetic" if has_cosmetic_benefit_qualifier else "drug",
            "rule": "21 CFR 700.35",
            "reason": (
                "Qualified cosmetic-benefit statement prevents drug classification."
                if has_cosmetic_benefit_qualifier
                else "Unqualified 'sunscreen' terminology causes the product to be regulated as a drug."
            ),
        }

    return {
        "allowed": True,
        "status": "not_listed_in_part_700",
        "rule": "21 CFR Part 700",
        "reason": f"Ingredient '{ingredient}' is not explicitly restricted under 21 CFR Part 700.",
    }
