"""Deterministic FDA Big 9 Allergen auditor (FALCPA, FASTER Act, & Jan 2025 5th Ed. Guidance)."""

from __future__ import annotations

import re
from typing import Any

# Non-allergen compound phrases masked before token scanning to prevent false positives
_NON_ALLERGEN_PHRASES: tuple[tuple[str, str], ...] = (
    ("buckwheat", "__pseudocereal__"),
    ("eggplant", "__vegetable__"),
    ("butternut squash", "__squash__"),
    ("butternut", "__non_major_nut__"),
    ("cocoa butter", "__plant_fat__"),
    ("shea butter", "__plant_fat__"),
    ("mango butter", "__plant_fat__"),
    ("kokum butter", "__plant_fat__"),
    ("peanut butter", "peanut __spread__"),
    ("almond butter", "almond __spread__"),
    ("cashew butter", "cashew __spread__"),
    ("hazelnut butter", "hazelnut __spread__"),
    ("walnut butter", "walnut __spread__"),
    ("pecan butter", "pecan __spread__"),
    ("pistachio butter", "pistachio __spread__"),
    ("macadamia butter", "macadamia __spread__"),
    ("sesame butter", "sesame __spread__"),
    ("sunflower butter", "sunflower __spread__"),
    ("sunflower seed butter", "sunflower seed __spread__"),
    ("apple butter", "apple __spread__"),
    ("almond milk", "almond __plant_base__"),
    ("cashew milk", "cashew __plant_base__"),
    ("hazelnut milk", "hazelnut __plant_base__"),
    ("walnut milk", "walnut __plant_base__"),
    ("macadamia milk", "macadamia __plant_base__"),
    ("pistachio milk", "pistachio __plant_base__"),
    ("coconut milk", "coconut __plant_base__"),
    ("coconut cream", "coconut __plant_extract__"),
    ("oat milk", "oat __plant_base__"),
    ("soy milk", "soy __plant_base__"),
    ("soymilk", "soy __plant_base__"),
    ("rice milk", "rice __plant_base__"),
    ("hemp milk", "hemp __plant_base__"),
    ("pea milk", "pea __plant_base__"),
    ("flax milk", "flax __plant_base__"),
    ("cream of tartar", "__acidulant__"),
    ("cream of coconut", "coconut __plant_extract__"),
    ("milkweed", "__herb__"),
    ("whey protein-free", "__free__"),
)

# FDA Jan 6, 2025 5th Edition Guidance: 12 recognized major Tree Nuts
_TREE_NUT_TERMS: dict[str, str] = {
    "almond": "Almond",
    "almonds": "Almond",
    "brazil nut": "Brazil nut",
    "brazil nuts": "Brazil nut",
    "cashew": "Cashew",
    "cashews": "Cashew",
    "filbert": "Hazelnut / Filbert",
    "filberts": "Hazelnut / Filbert",
    "hazelnut": "Hazelnut / Filbert",
    "hazelnuts": "Hazelnut / Filbert",
    "macadamia": "Macadamia nut",
    "macadamia nut": "Macadamia nut",
    "macadamia nuts": "Macadamia nut",
    "bush nut": "Macadamia nut",
    "pecan": "Pecan",
    "pecans": "Pecan",
    "pine nut": "Pine nut / Pinyon nut",
    "pine nuts": "Pine nut / Pinyon nut",
    "pignoli": "Pine nut / Pinyon nut",
    "pinyon nut": "Pine nut / Pinyon nut",
    "pinon nut": "Pine nut / Pinyon nut",
    "pistachio": "Pistachio",
    "pistachios": "Pistachio",
    "black walnut": "Black walnut",
    "california walnut": "California walnut",
    "english walnut": "English / Persian walnut",
    "persian walnut": "English / Persian walnut",
    "heartnut": "Heartnut / Japanese walnut",
    "japanese walnut": "Heartnut / Japanese walnut",
    "walnut": "Walnut",
    "walnuts": "Walnut",
    "marzipan": "Almond",
    "praline": "Pecan / Hazelnut",
    "gianduja": "Hazelnut / Filbert",
}

# Nuts explicitly removed from major allergen Tree Nut list in FDA Jan 6, 2025 Guidance
_EXCLUDED_2025_NUTS: tuple[str, ...] = (
    "coconut",
    "chestnut",
    "chestnuts",
    "beech nut",
    "beechnut",
    "ginkgo nut",
    "hickory nut",
    "kola nut",
    "cola nut",
    "palm nut",
    "pili nut",
    "shea nut",
    "shea",
    "chinquapin",
)

# Specific Fish and Crustacean species (requires species declaration under 21 U.S.C. § 343(w)(2))
_FISH_TERMS: dict[str, str] = {
    "anchovy": "Anchovy",
    "anchovies": "Anchovy",
    "bass": "Bass",
    "catfish": "Catfish",
    "cod": "Cod",
    "flounder": "Flounder",
    "grouper": "Grouper",
    "haddock": "Haddock",
    "halibut": "Halibut",
    "herring": "Herring",
    "mackerel": "Mackerel",
    "mahi mahi": "Mahi mahi",
    "perch": "Perch",
    "pike": "Pike",
    "pollock": "Pollock",
    "salmon": "Salmon",
    "sardine": "Sardine",
    "sardines": "Sardine",
    "snapper": "Snapper",
    "sole": "Sole",
    "swordfish": "Swordfish",
    "tilapia": "Tilapia",
    "trout": "Trout",
    "tuna": "Tuna",
    "surimi": "Fish (specify species)",
    "fish gelatin": "Fish (specify species)",
    "fish sauce": "Fish (specify species)",
    "worcestershire sauce": "Anchovy (verify Worcestershire source)",
}

_CRUSTACEAN_TERMS: dict[str, str] = {
    "crab": "Crab",
    "crawfish": "Crawfish",
    "crayfish": "Crayfish",
    "krill": "Krill",
    "langoustine": "Langoustine",
    "lobster": "Lobster",
    "prawn": "Prawn",
    "prawns": "Prawn",
    "shrimp": "Shrimp",
}

_NON_MAJOR_MOLLUSKS: tuple[str, ...] = ("clam", "clams", "mussel", "mussels", "oyster", "oysters", "scallop", "scallops", "squid", "octopus")

# Direct keywords & hidden derivatives for the remaining 6 major allergens
_ALLERGEN_SYNONYMS: dict[str, dict[str, Any]] = {
    "milk": {
        "display": "Milk",
        "explicit_terms": ("milk", "cow milk", "goat milk", "sheep milk", "water buffalo milk"),
        "derivative_terms": (
            "casein",
            "caseinate",
            "sodium caseinate",
            "calcium caseinate",
            "potassium caseinate",
            "rennet casein",
            "whey",
            "whey protein",
            "whey powder",
            "lactalbumin",
            "lactoglobulin",
            "lactoferrin",
            "lactose",
            "butter",
            "butterfat",
            "butter oil",
            "ghee",
            "buttermilk",
            "cheese",
            "cheddar",
            "parmesan",
            "mozzarella",
            "cream",
            "heavy cream",
            "sour cream",
            "yogurt",
            "kefir",
            "curds",
            "custard",
            "nonfat dry milk",
            "skim milk",
            "whole milk powder",
            "condensed milk",
            "evaporated milk",
            "milkfat",
            "milk protein",
            "milk solids",
        ),
    },
    "eggs": {
        "display": "Egg",
        "explicit_terms": ("egg", "eggs", "chicken egg", "duck egg", "goose egg", "quail egg"),
        "derivative_terms": (
            "albumin",
            "albumen",
            "ovalbumin",
            "ovomucoid",
            "ovovitellin",
            "ovoglobulin",
            "livetin",
            "lysozyme",
            "egg white",
            "egg yolk",
            "dried egg",
            "whole egg",
            "powdered egg",
            "meringue",
            "mayonnaise",
            "eggnog",
            "egg lecithin",
        ),
    },
    "peanuts": {
        "display": "Peanut",
        "explicit_terms": ("peanut", "peanuts"),
        "derivative_terms": (
            "peanut flour",
            "peanut protein",
            "arachis oil",
            "groundnut",
            "goober",
            "beer nuts",
            "monkey nuts",
        ),
    },
    "wheat": {
        "display": "Wheat",
        "explicit_terms": ("wheat", "whole wheat", "wheat flour", "enriched wheat flour"),
        "derivative_terms": (
            "durum",
            "semolina",
            "spelt",
            "kamut",
            "khorasan",
            "einkorn",
            "emmer",
            "triticale",
            "farina",
            "farro",
            "bulgur",
            "couscous",
            "seitan",
            "vital wheat gluten",
            "wheat gluten",
            "wheat starch",
            "wheat bran",
            "wheat germ",
            "hydrolyzed wheat protein",
            "matzoh",
            "matzo",
            "graham flour",
            "bread flour",
            "cake flour",
            "pastry flour",
            "all-purpose flour",
        ),
    },
    "soybeans": {
        "display": "Soy",
        "explicit_terms": ("soy", "soybean", "soybeans", "soya"),
        "derivative_terms": (
            "soy lecithin",
            "soy protein",
            "soy protein isolate",
            "soy protein concentrate",
            "soy flour",
            "soy sauce",
            "tamari",
            "shoyu",
            "tofu",
            "tempeh",
            "edamame",
            "miso",
            "natto",
            "okara",
            "textured vegetable protein",
            "tvp",
            "hydrolyzed soy protein",
            "hydrolyzed vegetable protein",
        ),
    },
    "sesame": {
        "display": "Sesame",
        "explicit_terms": ("sesame", "sesame seed", "sesame seeds"),
        "derivative_terms": (
            "tahini",
            "halva",
            "halvah",
            "gomashio",
            "benne",
            "benne seed",
            "gingelly",
            "gingelly oil",
            "til",
            "sesamum indicum",
            "sesame paste",
            "sesame flour",
            "toasted sesame oil",
            "unrefined sesame oil",
            "cold-pressed sesame oil",
            "sesamol",
        ),
    },
}

_TREE_NUT_DERIVATIVE_ONLY = frozenset({"marzipan", "praline", "gianduja"})
_FISH_DERIVATIVE_ONLY = frozenset({"surimi", "worcestershire sauce"})

_REFINED_OIL_EXEMPTIONS: tuple[tuple[str, str, str], ...] = (
    ("soybean oil", "soybeans", "Soy"),
    ("soy oil", "soybeans", "Soy"),
    ("peanut oil", "peanuts", "Peanut"),
    ("sesame oil", "sesame", "Sesame"),
    ("fish oil", "fish", "Fish"),
)

_UNREFINED_MODIFIERS = ("unrefined", "cold-pressed", "cold pressed", "expeller", "toasted", "virgin", "crude")
_REFINED_MODIFIERS = ("highly refined", "refined")


def _mask_non_allergens(text: str) -> str:
    masked = text.lower()
    for phrase, replacement in _NON_ALLERGEN_PHRASES:
        masked = re.sub(rf"\b{re.escape(phrase)}\b", replacement, masked)
    return masked


def _contains_term(text: str, term: str) -> bool:
    return bool(re.search(rf"\b{re.escape(term)}\b", text))


def _normalize_ingredients(ingredients: list[str] | str) -> list[str]:
    if isinstance(ingredients, str):
        # Split on commas outside parentheses when possible, keeping simple split clean
        parts = [p.strip() for p in re.split(r",(?![^()]*\))", ingredients) if p.strip()]
        return parts
    return [str(x).strip() for x in ingredients if str(x).strip()]


def _parse_contains_statement(contains_statement: str | None) -> tuple[bool, list[str]]:
    if not contains_statement or not contains_statement.strip():
        return False, []
    cleaned = re.sub(r"^\s*contains\s*:\s*", "", contains_statement.strip(), flags=re.IGNORECASE)
    cleaned = cleaned.rstrip(".")
    tokens = [t.strip() for t in re.split(r"[,;/]+|\band\b", cleaned, flags=re.IGNORECASE) if t.strip()]
    return True, tokens


def _match_oil_exemption(ing_lower: str) -> tuple[str, str] | None:
    for oil_phrase, allergen_key, display in _REFINED_OIL_EXEMPTIONS:
        if _contains_term(ing_lower, oil_phrase):
            has_unrefined = any(mod in ing_lower for mod in _UNREFINED_MODIFIERS)
            has_refined = any(mod in ing_lower for mod in _REFINED_MODIFIERS)
            if has_refined and not has_unrefined:
                return allergen_key, display
    return None


def evaluate_allergens(
    *,
    ingredients: list[str] | str,
    contains_statement: str | None = None,
    advisory_statement: str | None = None,
) -> dict[str, Any]:
    """Deterministically detect Big 9 allergens & validate FALCPA / FASTER Act labeling."""
    ing_list = _normalize_ingredients(ingredients)
    has_contains, contains_tokens = _parse_contains_statement(contains_statement)
    contains_lower = " , ".join(t.lower() for t in contains_tokens)

    detected: dict[str, dict[str, Any]] = {}
    exempt_refined_oils: list[dict[str, str]] = []
    non_major_notes: list[str] = []

    def _record(key: str, display: str, ing: str, match_term: str, *, explicit_in_ing: bool, species: str | None = None) -> None:
        entry = detected.setdefault(
            key,
            {
                "allergen": key,
                "display_name": display,
                "matched_ingredients": [],
                "species_detected": [],
                "explicitly_named_in_ingredients": False,
            },
        )
        entry["matched_ingredients"].append({"ingredient": ing, "matched_term": match_term})
        if explicit_in_ing:
            entry["explicitly_named_in_ingredients"] = True
        if species and species not in entry["species_detected"]:
            entry["species_detected"].append(species)

    for raw_ing in ing_list:
        ing_lower = raw_ing.lower()
        oil_exempt = _match_oil_exemption(ing_lower)
        if oil_exempt:
            exempt_refined_oils.append({"ingredient": raw_ing, "allergen": oil_exempt[1]})
            continue

        masked = _mask_non_allergens(raw_ing)

        for key, spec in _ALLERGEN_SYNONYMS.items():
            matched_explicit = next((t for t in spec["explicit_terms"] if _contains_term(masked, t)), None)
            matched_deriv = next((t for t in spec["derivative_terms"] if _contains_term(masked, t)), None)
            if matched_explicit or matched_deriv:
                _record(
                    key,
                    spec["display"],
                    raw_ing,
                    matched_explicit or str(matched_deriv),
                    explicit_in_ing=bool(matched_explicit),
                )

        for term, sp_name in _TREE_NUT_TERMS.items():
            if _contains_term(masked, term):
                explicit_nut = (term not in _TREE_NUT_DERIVATIVE_ONLY) or any(
                    _contains_term(masked, k) for k in ("almond", "hazelnut", "pecan", "walnut", "cashew", "pistachio")
                )
                _record("tree_nuts", "Tree Nuts", raw_ing, term, explicit_in_ing=explicit_nut, species=sp_name)
                break

        for term, sp_name in _FISH_TERMS.items():
            if _contains_term(masked, term):
                explicit_fish = (term not in _FISH_DERIVATIVE_ONLY) or _contains_term(masked, "fish") or _contains_term(masked, "anchovy")
                _record("fish", "Fish", raw_ing, term, explicit_in_ing=explicit_fish, species=sp_name)
                break

        for term, sp_name in _CRUSTACEAN_TERMS.items():
            if _contains_term(masked, term):
                _record("crustacean_shellfish", "Crustacean Shellfish", raw_ing, term, explicit_in_ing=True, species=sp_name)
                break

        for excl in _EXCLUDED_2025_NUTS:
            if _contains_term(ing_lower, excl):
                non_major_notes.append(
                    f"'{raw_ing}' ({excl}) was removed from FDA major tree nut allergens on Jan 6, 2025 (5th Ed. Guidance); declare by common name only, not in 'Contains: Tree Nuts'."
                )
                break

        for mol in _NON_MAJOR_MOLLUSKS:
            if _contains_term(ing_lower, mol):
                non_major_notes.append(
                    f"'{raw_ing}' ({mol}) is a mollusk — NOT a US FALCPA major allergen (note: regulated in EU/Canada)."
                )
                break

    issues: list[str] = []
    required_contains: list[str] = []

    for key, info in detected.items():
        if key == "tree_nuts":
            specifics = info["species_detected"]
            required_contains.extend(specifics)
            if has_contains:
                missing_nuts = [
                    sp
                    for sp in specifics
                    if not any(part.strip() in contains_lower for part in sp.lower().split("/"))
                ]
                if "tree nut" in contains_lower and missing_nuts:
                    issues.append(
                        f"Specific Tree Nut species ({', '.join(specifics)}) must be declared instead of generic 'Tree Nuts' (21 U.S.C. § 343(w)(2))."
                    )
                elif missing_nuts:
                    issues.append(
                        f"'Contains:' statement must declare all major allergens present, including {', '.join(missing_nuts)}."
                    )
            elif not info["explicitly_named_in_ingredients"]:
                src = ", ".join(m["ingredient"] for m in info["matched_ingredients"])
                issues.append(
                    f"Hidden Tree Nut derivative ({src}) lacks plain-language parenthetical species (e.g. '({specifics[0].lower()})') or a 'Contains:' declaration."
                )
        elif key in ("fish", "crustacean_shellfish"):
            specifics = info["species_detected"]
            required_contains.extend(specifics)
            if has_contains:
                missing_sp = [s for s in specifics if s.lower().split(" (")[0] not in contains_lower]
                if missing_sp:
                    issues.append(
                        f"'Contains:' statement must name specific {info['display_name'].lower()} species: {', '.join(missing_sp)} (21 U.S.C. § 343(w)(2))."
                    )
            elif not info["explicitly_named_in_ingredients"]:
                src = ", ".join(m["ingredient"] for m in info["matched_ingredients"])
                issues.append(
                    f"Hidden {info['display_name']} derivative ({src}) lacks plain-language species or a 'Contains:' declaration."
                )
        else:
            disp = info["display_name"]
            required_contains.append(disp)
            in_contains = disp.lower() in contains_lower if has_contains else False
            if has_contains and not in_contains:
                issues.append(
                    f"'Contains:' statement omits detected major allergen '{disp}' (all major allergens present must appear when a Contains statement is used)."
                )
            elif not has_contains and not info["explicitly_named_in_ingredients"]:
                src = ", ".join(m["ingredient"] for m in info["matched_ingredients"])
                issues.append(
                    f"Hidden {disp} derivative ({src}) lacks plain-language parenthetical '({disp.lower()})' or a 'Contains: {disp}' declaration."
                )

    # Check wrong Coconut inclusion inside Contains statement (FDA Jan 2025 5th Ed.)
    if has_contains and "coconut" in contains_lower:
        issues.append(
            "'Coconut' should not be included in a 'Contains:' major allergen statement per FDA 5th Edition Guidance (Jan 6, 2025)."
        )

    if advisory_statement and issues:
        non_major_notes.append(
            "Precautionary advisory statements ('May contain...') never substitute for mandatory FALCPA/FASTER Act declaration of intentional allergens."
        )

    compliant = len(issues) == 0
    return {
        "compliant": compliant,
        "status": "compliant" if compliant else "missing_or_incomplete_allergen_declaration",
        "detected_allergens": [
            {
                "allergen": v["allergen"],
                "display_name": v["display_name"],
                "species": v["species_detected"],
                "matched_ingredients": v["matched_ingredients"],
                "explicitly_named_in_ingredients": v["explicitly_named_in_ingredients"],
            }
            for v in detected.values()
        ],
        "recommended_contains_statement": (
            f"Contains: {', '.join(dict.fromkeys(required_contains))}." if required_contains else "None required"
        ),
        "issues": issues,
        "exempt_refined_oils": exempt_refined_oils,
        "advisory_notes": non_major_notes,
        "rule": "FALCPA (21 U.S.C. § 343(w)), FASTER Act (Sesame), & FDA Allergen Guidance 5th Ed. (Jan 2025)",
    }
