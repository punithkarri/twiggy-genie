"""Dietary compatibility rules aligned strictly with twiggy_genie_v1 semantics."""

from __future__ import annotations

VALID_DIETS: frozenset[str] = frozenset({"veg", "jain", "eggetarian", "nonveg"})

# Dataset uses veg_type in {'veg', 'egg', 'nonveg'} and boolean jain_friendly.
def normalize_diet(raw: str | None) -> str:
    if not raw:
        return "veg"
    cleaned = raw.strip().lower().replace("-", "").replace("_", "")
    mapping = {
        "veg": "veg",
        "vegetarian": "veg",
        "jain": "jain",
        "eggetarian": "eggetarian",
        "egg": "eggetarian",
        "nonveg": "nonveg",
        "nonvegetarian": "nonveg",
    }
    return mapping.get(cleaned, cleaned)


def is_dish_diet_compatible(
    user_diet: str,
    veg_type: str,
    jain_friendly: bool,
) -> tuple[bool, str | None]:
    """Return (allowed, reason_if_blocked)."""
    diet = normalize_diet(user_diet)
    vt = (veg_type or "").strip().lower()

    if diet == "jain":
        if vt != "veg":
            return False, f"Jain diet excludes '{vt}' dishes"
        if not bool(jain_friendly):
            return False, "Dish is not marked jain_friendly"
        return True, None

    if diet == "veg":
        if vt != "veg":
            return False, f"Vegetarian diet excludes '{vt}' dishes"
        return True, None

    if diet == "eggetarian":
        if vt not in ("veg", "egg"):
            return False, f"Eggetarian diet excludes '{vt}' dishes"
        return True, None

    if diet == "nonveg":
        return True, None

    # Conservative default for unknown diet label
    return False, f"Unsupported diet constraint '{user_diet}'"


def most_restrictive_diet(profile_diet: str, requested_diet: str | None) -> str:
    """Never let a request silently relax a user's stored dietary restriction."""
    rank = {"nonveg": 0, "eggetarian": 1, "veg": 2, "jain": 3}
    p = normalize_diet(profile_diet)
    if not requested_diet:
        return p
    r = normalize_diet(requested_diet)
    if r not in rank:
        return p
    return p if rank.get(p, 3) >= rank[r] else r
