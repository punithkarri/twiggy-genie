"""Allergen alias normalization and conservative checking against dataset vocabulary.

Canonical dataset allergens (7): dairy, gluten, soy, peanut, tree_nut, egg, shellfish.
"""

from __future__ import annotations

import re
from typing import Iterable

CANONICAL_ALLERGENS: frozenset[str] = frozenset(
    {"dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"}
)

_ALIAS_MAP: dict[str, str] = {
    # peanut
    "peanut": "peanut",
    "peanuts": "peanut",
    "groundnut": "peanut",
    "groundnuts": "peanut",
    "moongfali": "peanut",
    "mungfali": "peanut",
    "arachis": "peanut",
    # tree_nut
    "tree_nut": "tree_nut",
    "tree nut": "tree_nut",
    "tree nuts": "tree_nut",
    "treenut": "tree_nut",
    "treenuts": "tree_nut",
    "nut": "tree_nut",
    "nuts": "tree_nut",
    "almond": "tree_nut",
    "almonds": "tree_nut",
    "cashew": "tree_nut",
    "cashews": "tree_nut",
    "kaju": "tree_nut",
    "walnut": "tree_nut",
    "walnuts": "tree_nut",
    "pistachio": "tree_nut",
    "pistachios": "tree_nut",
    "pista": "tree_nut",
    "hazelnut": "tree_nut",
    "hazelnuts": "tree_nut",
    "pecan": "tree_nut",
    "pecans": "tree_nut",
    "badam": "tree_nut",
    # dairy
    "dairy": "dairy",
    "milk": "dairy",
    "lactose": "dairy",
    "cheese": "dairy",
    "butter": "dairy",
    "ghee": "dairy",
    "cream": "dairy",
    "curd": "dairy",
    "yogurt": "dairy",
    "yoghurt": "dairy",
    "paneer": "dairy",
    "whey": "dairy",
    "casein": "dairy",
    "malai": "dairy",
    "dahi": "dairy",
    # gluten
    "gluten": "gluten",
    "wheat": "gluten",
    "maida": "gluten",
    "atta": "gluten",
    "flour": "gluten",
    "barley": "gluten",
    "rye": "gluten",
    "seitan": "gluten",
    # soy
    "soy": "soy",
    "soya": "soy",
    "soybean": "soy",
    "soybeans": "soy",
    "soya bean": "soy",
    "soy sauce": "soy",
    "tofu": "soy",
    "edamame": "soy",
    "miso": "soy",
    "tempeh": "soy",
    # egg
    "egg": "egg",
    "eggs": "egg",
    "egg white": "egg",
    "egg yolk": "egg",
    "anda": "egg",
    "omelette": "egg",
    "mayo": "egg",
    "mayonnaise": "egg",
    # shellfish
    "shellfish": "shellfish",
    "prawn": "shellfish",
    "prawns": "shellfish",
    "shrimp": "shellfish",
    "crab": "shellfish",
    "lobster": "shellfish",
    "mussel": "shellfish",
    "mussels": "shellfish",
    "oyster": "shellfish",
    "oysters": "shellfish",
    "clam": "shellfish",
    "clams": "shellfish",
    "squid": "shellfish",
    "calamari": "shellfish",
    "crustacean": "shellfish",
    "crustaceans": "shellfish",
}


def normalize_allergen(raw: str) -> str:
    """Normalize an allergen token or alias to a canonical lowercase string."""
    cleaned = re.sub(r"[-_]+", " ", raw.strip().lower())
    cleaned = re.sub(r"\s+", " ", cleaned)
    if not cleaned:
        return ""
    if cleaned in _ALIAS_MAP:
        return _ALIAS_MAP[cleaned]
    underscored = cleaned.replace(" ", "_")
    if underscored in CANONICAL_ALLERGENS:
        return underscored
    if cleaned.endswith("s") and cleaned[:-1] in _ALIAS_MAP:
        return _ALIAS_MAP[cleaned[:-1]]
    return underscored


def normalize_allergen_list(values: Iterable[str] | None) -> list[str]:
    """Return sorted deduplicated canonical allergen strings."""
    if not values:
        return []
    result: set[str] = set()
    for val in values:
        if not isinstance(val, str):
            continue
        norm = normalize_allergen(val)
        if norm:
            result.add(norm)
    return sorted(result)


def find_allergen_conflicts(
    user_allergens: Iterable[str] | None,
    dish_allergens: Iterable[str] | None,
) -> list[str]:
    """Return canonical allergens present in dish that conflict with user restrictions.

    Conservative handling: if dish_allergens is None (missing/uncertain), flag as uncertain.
    """
    user_set = set(normalize_allergen_list(user_allergens))
    if not user_set:
        return []
    if dish_allergens is None:
        return ["unknown_allergen_data"]
    dish_set = set(normalize_allergen_list(dish_allergens))
    return sorted(user_set.intersection(dish_set))
