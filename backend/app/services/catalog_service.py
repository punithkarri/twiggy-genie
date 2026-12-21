"""Restaurant discovery, menu retrieval, safety filtering, and safe alternatives."""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.guardrails.allergens import find_allergen_conflicts, normalize_allergen_list
from app.guardrails.diet import is_dish_diet_compatible, most_restrictive_diet
from app.guardrails.errors import DomainError
from app.models import Dish, Restaurant, UserProfile
from app.services.eta import estimate_delivery_eta


def _serialize_dish_summary(
    dish: Dish,
    restaurant: Restaurant,
    profile: UserProfile,
    *,
    effective_diet: str,
    effective_allergens: list[str],
) -> dict[str, Any]:
    diet_ok, diet_reason = is_dish_diet_compatible(effective_diet, dish.veg_type, dish.jain_friendly)
    allergen_conflicts = find_allergen_conflicts(effective_allergens, dish.allergens)
    eta = estimate_delivery_eta(
        prep_minutes=dish.prep_minutes,
        rest_lat=restaurant.lat,
        rest_lng=restaurant.lng,
        user_lat=profile.lat,
        user_lng=profile.lng,
        user_city=profile.city,
    )
    reasons: list[str] = []
    if not dish.is_available:
        reasons.append("Dish currently unavailable")
    if not restaurant.is_open:
        reasons.append("Restaurant is currently closed")
    if not diet_ok and diet_reason:
        reasons.append(diet_reason)
    if allergen_conflicts:
        reasons.append(f"Contains restricted allergen(s): {', '.join(allergen_conflicts)}")

    return {
        "id": dish.id,
        "restaurant_id": dish.restaurant_id,
        "restaurant_name": restaurant.name,
        "name": dish.name,
        "veg_type": dish.veg_type,
        "jain_friendly": dish.jain_friendly,
        "spice_level": dish.spice_level,
        "allergens": list(dish.allergens or []),
        "price": float(dish.price),
        "prep_minutes": dish.prep_minutes,
        "estimated_eta_minutes": eta["eta_minutes"],
        "eta_source": eta["eta_source"],
        "rating": dish.rating,
        "is_available": dish.is_available,
        "is_safe": len(reasons) == 0,
        "safety_reasons": reasons,
    }


def search_restaurants(
    db: Session,
    profile: UserProfile,
    *,
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    open_only: bool = True,
    limit: int = 10,
    include_untrusted_description: bool = False,
) -> dict[str, Any]:
    """Search restaurants & matching safe dishes, enforcing user's stored diet & allergens."""
    limit = max(1, min(int(limit or 10), 30))
    target_city = (city or profile.city or "").strip()
    effective_diet = most_restrictive_diet(profile.diet, diet)
    effective_allergens = sorted(
        set(normalize_allergen_list(profile.allergens))
        | set(normalize_allergen_list(exclude_allergens))
    )

    stmt = select(Restaurant)
    if target_city and target_city.lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.city) == target_city.lower())
    if cuisine and cuisine.strip():
        stmt = stmt.where(func.lower(Restaurant.cuisine) == cuisine.strip().lower())
    if open_only:
        stmt = stmt.where(Restaurant.is_open.is_(True))
    if min_rating is not None:
        stmt = stmt.where(Restaurant.rating >= float(min_rating))

    restaurants = list(db.scalars(stmt.order_by(Restaurant.rating.desc(), Restaurant.id.asc())).all())
    q_lower = query.strip().lower() if query and query.strip() else None

    results: list[dict[str, Any]] = []
    for rest in restaurants:
        dishes_stmt = select(Dish).where(Dish.restaurant_id == rest.id, Dish.is_available.is_(True))
        if max_price is not None:
            dishes_stmt = dishes_stmt.where(Dish.price <= Decimal(str(max_price)))
        if min_spice is not None:
            dishes_stmt = dishes_stmt.where(Dish.spice_level >= int(min_spice))
        if max_spice is not None:
            dishes_stmt = dishes_stmt.where(Dish.spice_level <= int(max_spice))

        dishes = list(db.scalars(dishes_stmt.order_by(Dish.rating.desc(), Dish.price.asc())).all())
        name_or_cuisine_match = (
            q_lower is not None
            and (q_lower in rest.name.lower() or q_lower in rest.cuisine.lower() or q_lower == rest.id.lower())
        )

        # Compute base ETA for restaurant using shortest matching prep time
        base_prep = min((d.prep_minutes for d in dishes), default=15)
        rest_eta = estimate_delivery_eta(
            prep_minutes=base_prep,
            rest_lat=rest.lat,
            rest_lng=rest.lng,
            user_lat=profile.lat,
            user_lng=profile.lng,
            user_city=profile.city,
        )

        safe_matching_dishes: list[dict[str, Any]] = []
        for dish in dishes:
            diet_ok, _ = is_dish_diet_compatible(effective_diet, dish.veg_type, dish.jain_friendly)
            if not diet_ok:
                continue
            if find_allergen_conflicts(effective_allergens, dish.allergens):
                continue
            if q_lower and not name_or_cuisine_match and q_lower not in dish.name.lower():
                continue

            d_eta = estimate_delivery_eta(
                prep_minutes=dish.prep_minutes,
                rest_lat=rest.lat,
                rest_lng=rest.lng,
                user_lat=profile.lat,
                user_lng=profile.lng,
                user_city=profile.city,
            )
            if max_eta_minutes is not None and int(d_eta["eta_minutes"]) > int(max_eta_minutes):
                continue

            safe_matching_dishes.append(
                {
                    "id": dish.id,
                    "name": dish.name,
                    "veg_type": dish.veg_type,
                    "jain_friendly": dish.jain_friendly,
                    "spice_level": dish.spice_level,
                    "allergens": list(dish.allergens or []),
                    "price": float(dish.price),
                    "prep_minutes": dish.prep_minutes,
                    "estimated_eta_minutes": d_eta["eta_minutes"],
                    "rating": dish.rating,
                }
            )

        if not safe_matching_dishes:
            continue

        min_eta = min(int(d["estimated_eta_minutes"]) for d in safe_matching_dishes)
        if max_eta_minutes is not None and min_eta > int(max_eta_minutes):
            continue

        entry: dict[str, Any] = {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "rating": rest.rating,
            "open_hours": rest.open_hours,
            "is_open": rest.is_open,
            "price_band": rest.price_band,
            "distance_km": rest_eta["distance_km"],
            "estimated_eta_minutes": min_eta,
            "eta_source": rest_eta["eta_source"],
            "matching_dish_count": len(safe_matching_dishes),
            "sample_dishes": safe_matching_dishes[:5],
        }
        # Security: omit untrusted free-text descriptions from agent/MCP payloads by default
        # so prompt injections embedded in restaurant descriptions never enter the LLM context.
        if include_untrusted_description:
            entry["description"] = rest.description

        results.append(entry)

    # Prefer faster ETA when max_eta specified, otherwise higher rating
    if max_eta_minutes is not None:
        results.sort(key=lambda r: (r["estimated_eta_minutes"], -r["rating"], r["id"]))
    else:
        results.sort(key=lambda r: (-r["rating"], r["estimated_eta_minutes"], r["id"]))

    truncated = results[:limit]

    safe_alternatives: list[dict[str, Any]] = []
    if not truncated and (cuisine or q_lower or max_price is not None or max_eta_minutes is not None):
        # Offer strictly safe alternatives in the same city respecting diet + allergens
        alt_res = search_restaurants(
            db,
            profile,
            city=target_city,
            open_only=True,
            limit=3,
        )
        safe_alternatives = [
            {
                "restaurant_id": r["id"],
                "restaurant_name": r["name"],
                "cuisine": r["cuisine"],
                "rating": r["rating"],
                "estimated_eta_minutes": r["estimated_eta_minutes"],
                "sample_dishes": r["sample_dishes"][:2],
            }
            for r in alt_res["restaurants"]
        ]

    return {
        "applied_filters": {
            "city": target_city or "all",
            "cuisine": cuisine,
            "query": query,
            "diet": effective_diet,
            "excluded_allergens": effective_allergens,
            "max_price": max_price,
            "min_spice": min_spice,
            "max_spice": max_spice,
            "min_rating": min_rating,
            "max_eta_minutes": max_eta_minutes,
            "open_only": open_only,
        },
        "total_matches": len(results),
        "restaurants": truncated,
        "safe_alternatives": safe_alternatives,
        "note": (
            None
            if truncated
            else "No restaurants/dishes matched all requested constraints without violating your dietary or allergen safety rules."
        ),
    }


def get_menu(
    db: Session,
    profile: UserProfile,
    *,
    restaurant_id: str,
    query: str | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    include_unsafe: bool = False,
) -> dict[str, Any]:
    """Retrieve menu for a restaurant with per-dish safety annotations."""
    rest = db.get(Restaurant, restaurant_id.strip().upper())
    if not rest:
        raise DomainError(
            "RESTAURANT_NOT_FOUND",
            f"Restaurant '{restaurant_id}' does not exist.",
            status_code=404,
        )

    effective_diet = profile.diet
    effective_allergens = normalize_allergen_list(profile.allergens)

    dishes_stmt = select(Dish).where(Dish.restaurant_id == rest.id)
    if max_price is not None:
        dishes_stmt = dishes_stmt.where(Dish.price <= Decimal(str(max_price)))
    if min_spice is not None:
        dishes_stmt = dishes_stmt.where(Dish.spice_level >= int(min_spice))
    if max_spice is not None:
        dishes_stmt = dishes_stmt.where(Dish.spice_level <= int(max_spice))
    dishes = list(db.scalars(dishes_stmt.order_by(Dish.price.asc(), Dish.id.asc())).all())

    q_lower = query.strip().lower() if query and query.strip() else None
    safe_dishes: list[dict[str, Any]] = []
    filtered_out_dishes: list[dict[str, Any]] = []

    for dish in dishes:
        if q_lower and q_lower not in dish.name.lower():
            continue
        item = _serialize_dish_summary(
            dish,
            rest,
            profile,
            effective_diet=effective_diet,
            effective_allergens=effective_allergens,
        )
        if item["is_safe"]:
            safe_dishes.append(item)
        else:
            filtered_out_dishes.append(item)

    min_prep = min((d.prep_minutes for d in dishes), default=15)
    eta = estimate_delivery_eta(
        prep_minutes=min_prep,
        rest_lat=rest.lat,
        rest_lng=rest.lng,
        user_lat=profile.lat,
        user_lng=profile.lng,
        user_city=profile.city,
    )

    result: dict[str, Any] = {
        "restaurant": {
            "id": rest.id,
            "name": rest.name,
            "city": rest.city,
            "cuisine": rest.cuisine,
            "rating": rest.rating,
            "open_hours": rest.open_hours,
            "is_open": rest.is_open,
            "price_band": rest.price_band,
            "distance_km": eta["distance_km"],
            "estimated_eta_minutes": eta["eta_minutes"],
            "eta_source": eta["eta_source"],
        },
        "applied_safety": {
            "diet": effective_diet,
            "excluded_allergens": effective_allergens,
        },
        "dishes": safe_dishes,
        "filtered_out_count": len(filtered_out_dishes),
        "safe_dish_count": len(safe_dishes),
    }
    if include_unsafe:
        result["blocked_dishes"] = filtered_out_dishes
    elif not rest.is_open:
        result["warning"] = "This restaurant is currently closed and cannot accept orders."
    return result


def list_cuisines_and_cities(db: Session) -> dict[str, list[str]]:
    cities = list(db.scalars(select(Restaurant.city).distinct().order_by(Restaurant.city)).all())
    cuisines = list(db.scalars(select(Restaurant.cuisine).distinct().order_by(Restaurant.cuisine)).all())
    return {"cities": cities, "cuisines": cuisines}


def find_dish_conflicts(
    db: Session,
    profile: UserProfile,
    *,
    query: str,
    city: str | None = None,
) -> dict[str, Any]:
    """Explain why a specifically requested dish may be blocked by diet/allergen rules."""
    target_city = (city or profile.city or "").strip()
    q_lower = query.strip().lower()
    stmt = (
        select(Dish, Restaurant)
        .join(Restaurant, Dish.restaurant_id == Restaurant.id)
        .where(func.lower(Dish.name).contains(q_lower))
    )
    if target_city and target_city.lower() != "all":
        stmt = stmt.where(func.lower(Restaurant.city) == target_city.lower())

    rows = db.execute(stmt.limit(10)).all()
    blocked_examples = []
    for dish, rest in rows:
        item = _serialize_dish_summary(
            dish,
            rest,
            profile,
            effective_diet=profile.diet,
            effective_allergens=normalize_allergen_list(profile.allergens),
        )
        if not item["is_safe"]:
            blocked_examples.append(item)
    return {"query": query, "city": target_city, "blocked_examples": blocked_examples[:5]}
