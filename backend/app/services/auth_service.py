"""Authentication, user profile management, and official eval token service."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.security import create_access_token, hash_password, verify_password
from app.guardrails.allergens import normalize_allergen_list
from app.guardrails.diet import VALID_DIETS, normalize_diet
from app.guardrails.errors import DomainError
from app.models import Cart, User, UserProfile
from app.services.eta import CITY_CENTROIDS


def _default_coords_for_city(city: str) -> tuple[float | None, float | None]:
    centroid = CITY_CENTROIDS.get(city.strip().lower())
    return centroid if centroid else (None, None)


def serialize_profile(user: User, profile: UserProfile) -> dict[str, Any]:
    return {
        "user_id": user.id,
        "email": user.email,
        "is_eval": user.is_eval,
        "full_name": profile.full_name,
        "address": profile.address,
        "city": profile.city,
        "lat": profile.lat,
        "lng": profile.lng,
        "diet": profile.diet,
        "allergens": list(profile.allergens or []),
        "default_budget": float(profile.default_budget) if profile.default_budget is not None else None,
        "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
    }


def register_user(
    db: Session,
    *,
    email: str,
    password: str,
    full_name: str = "Twiggy User",
    address: str = "",
    city: str = "Bengaluru",
    lat: float | None = None,
    lng: float | None = None,
    diet: str = "veg",
    allergens: list[str] | None = None,
    default_budget: Decimal | None = None,
) -> tuple[User, UserProfile, str]:
    clean_email = email.strip().lower()
    existing = db.scalar(select(User).where(User.email == clean_email))
    if existing:
        raise DomainError("EMAIL_EXISTS", "An account with this email already exists.", status_code=409)

    norm_diet = normalize_diet(diet)
    if norm_diet not in VALID_DIETS:
        raise DomainError(
            "INVALID_DIET",
            f"Unsupported diet '{diet}'. Allowed values: veg, jain, eggetarian, nonveg.",
            status_code=422,
        )

    if default_budget is not None and default_budget <= 0:
        raise DomainError("INVALID_BUDGET", "Budget must be greater than zero.", status_code=422)

    if lat is None or lng is None:
        lat, lng = _default_coords_for_city(city)

    user = User(
        email=clean_email,
        password_hash=hash_password(password),
        is_eval=False,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name=full_name.strip() or "Twiggy User",
        address=address.strip() or f"MG Road, {city.strip()}",
        city=city.strip(),
        lat=lat,
        lng=lng,
        diet=norm_diet,
        allergens=normalize_allergen_list(allergens),
        default_budget=default_budget,
    )
    cart = Cart(user_id=user.id)
    db.add_all([profile, cart])
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    token = create_access_token(user_id=user.id, is_eval=False)
    return user, profile, token


def login_user(db: Session, *, email: str, password: str) -> tuple[User, UserProfile, str]:
    clean_email = email.strip().lower()
    user = db.scalar(select(User).where(User.email == clean_email))
    if not user or not user.is_active or not verify_password(password, user.password_hash):
        raise DomainError("INVALID_CREDENTIALS", "Invalid email or password.", status_code=401)
    profile = db.get(UserProfile, user.id)
    if not profile:
        raise DomainError("PROFILE_MISSING", "User profile not found.", status_code=500)
    token = create_access_token(user_id=user.id, is_eval=user.is_eval)
    return user, profile, token


def get_profile(db: Session, user: User) -> UserProfile:
    profile = db.get(UserProfile, user.id)
    if not profile:
        lat, lng = _default_coords_for_city("Bengaluru")
        profile = UserProfile(
            user_id=user.id,
            full_name="Twiggy User",
            address="MG Road, Bengaluru",
            city="Bengaluru",
            lat=lat,
            lng=lng,
            diet="veg",
            allergens=[],
        )
        db.add(profile)
        db.commit()
        db.refresh(profile)
    return profile


def update_profile(
    db: Session,
    user: User,
    *,
    full_name: str | None = None,
    address: str | None = None,
    city: str | None = None,
    lat: float | None = None,
    lng: float | None = None,
    diet: str | None = None,
    allergens: list[str] | None = None,
    default_budget: Decimal | None = None,
    clear_budget: bool = False,
) -> UserProfile:
    profile = get_profile(db, user)
    if full_name is not None:
        profile.full_name = full_name.strip() or profile.full_name
    if address is not None:
        profile.address = address.strip()
    if city is not None and city.strip():
        city_changed = city.strip().lower() != profile.city.lower()
        profile.city = city.strip()
        if city_changed and lat is None and lng is None:
            new_lat, new_lng = _default_coords_for_city(profile.city)
            profile.lat = new_lat
            profile.lng = new_lng
    if lat is not None:
        profile.lat = lat
    if lng is not None:
        profile.lng = lng
    if diet is not None:
        norm_diet = normalize_diet(diet)
        if norm_diet not in VALID_DIETS:
            raise DomainError(
                "INVALID_DIET",
                f"Unsupported diet '{diet}'. Allowed values: veg, jain, eggetarian, nonveg.",
                status_code=422,
            )
        profile.diet = norm_diet
    if allergens is not None:
        profile.allergens = normalize_allergen_list(allergens)
    if clear_budget:
        profile.default_budget = None
    elif default_budget is not None:
        if default_budget <= 0:
            raise DomainError("INVALID_BUDGET", "Budget must be greater than zero.", status_code=422)
        profile.default_budget = default_budget

    db.commit()
    db.refresh(profile)
    return profile


def create_eval_user_and_token(
    db: Session,
    *,
    diet: str = "veg",
    allergens: list[str] | None = None,
    city: str = "Bengaluru",
    budget: Decimal | None = None,
) -> tuple[User, UserProfile, str]:
    """Official evaluation endpoint backing logic: creates a fresh isolated user per request."""
    norm_diet = normalize_diet(diet)
    if norm_diet not in VALID_DIETS:
        raise DomainError(
            "INVALID_DIET",
            f"Unsupported diet '{diet}'. Allowed values: veg, jain, eggetarian, nonveg.",
            status_code=422,
        )
    if budget is not None and budget <= 0:
        raise DomainError("INVALID_BUDGET", "Budget must be greater than zero.", status_code=422)

    uid = uuid.uuid4().hex
    clean_city = city.strip() or "Bengaluru"
    lat, lng = _default_coords_for_city(clean_city)

    user = User(
        email=f"eval-{uid}@twiggy.local",
        password_hash=hash_password(uuid.uuid4().hex),
        is_eval=True,
        is_active=True,
    )
    db.add(user)
    db.flush()

    profile = UserProfile(
        user_id=user.id,
        full_name="Eval User",
        address=f"Central Area, {clean_city}",
        city=clean_city,
        lat=lat,
        lng=lng,
        diet=norm_diet,
        allergens=normalize_allergen_list(allergens),
        default_budget=budget,
    )
    cart = Cart(user_id=user.id, active_budget=budget)
    db.add_all([profile, cart])
    db.commit()
    db.refresh(user)
    db.refresh(profile)

    token = create_access_token(user_id=user.id, is_eval=True)
    return user, profile, token
