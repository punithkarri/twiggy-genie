"""Cart management with strict server-side pricing, Decimal precision, and guardrails."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from decimal import Decimal, ROUND_HALF_UP
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.guardrails.allergens import find_allergen_conflicts
from app.guardrails.diet import is_dish_diet_compatible
from app.guardrails.errors import DomainError
from app.models import (
    Cart,
    CartItem,
    Dish,
    OrderConfirmation,
    Restaurant,
    User,
    UserProfile,
)
from app.services.eta import estimate_delivery_eta

TWO_DP = Decimal("0.01")


def money(value: Decimal | int | float | str) -> Decimal:
    return Decimal(str(value)).quantize(TWO_DP, rounding=ROUND_HALF_UP)


def compute_totals(subtotal: Decimal) -> tuple[Decimal, Decimal, Decimal]:
    """Server-side pricing policy: configurable via env (defaults to ₹0 delivery, 0% tax)."""
    settings = get_settings()
    sub = money(subtotal)
    if sub == Decimal("0.00"):
        return sub, Decimal("0.00"), Decimal("0.00")
    delivery_fee = money(settings.delivery_fee)
    tax_amount = money(sub * settings.tax_rate)
    return sub, delivery_fee, tax_amount


def get_or_create_cart(db: Session, user: User) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user.id))
    if not cart:
        cart = Cart(user_id=user.id, version=1)
        db.add(cart)
        db.commit()
        db.refresh(cart)
    return cart


def invalidate_pending_confirmations(db: Session, cart: Cart) -> None:
    """Every cart mutation invalidates any unconsumed confirmations for that cart."""
    now = datetime.now(timezone.utc)
    db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
        )
        .values(invalidated_at=now)
        .execution_options(synchronize_session=False)
    )


def compute_cart_fingerprint(
    cart: Cart,
    items: list[tuple[CartItem, Dish]],
    total_amount: Decimal,
    delivery_address: str,
) -> str:
    payload = {
        "user_id": cart.user_id,
        "restaurant_id": cart.restaurant_id,
        "cart_version": cart.version,
        "delivery_address": delivery_address.strip(),
        "total_amount": str(money(total_amount)),
        "items": sorted(
            [
                {
                    "dish_id": dish.id,
                    "quantity": ci.quantity,
                    "unit_price": str(money(dish.price)),
                }
                for ci, dish in items
            ],
            key=lambda x: x["dish_id"],
        ),
    }
    encoded = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def effective_budget_for_cart(cart: Cart, profile: UserProfile) -> Decimal | None:
    if cart.active_budget is not None:
        return money(cart.active_budget)
    if profile.default_budget is not None:
        return money(profile.default_budget)
    return None


def validate_dish_safety(
    dish: Dish,
    restaurant: Restaurant,
    profile: UserProfile,
) -> None:
    """Enforce restaurant open status, dish availability, diet, and allergen guardrails."""
    if not restaurant.is_open:
        raise DomainError(
            "RESTAURANT_CLOSED",
            f"'{restaurant.name}' ({restaurant.id}) is currently closed and cannot accept orders.",
            status_code=400,
            details={"restaurant_id": restaurant.id, "open_hours": restaurant.open_hours},
        )
    if not dish.is_available:
        raise DomainError(
            "DISH_UNAVAILABLE",
            f"'{dish.name}' ({dish.id}) is currently unavailable.",
            status_code=400,
            details={"dish_id": dish.id},
        )
    diet_ok, diet_reason = is_dish_diet_compatible(profile.diet, dish.veg_type, dish.jain_friendly)
    if not diet_ok:
        raise DomainError(
            "DIET_VIOLATION",
            f"Cannot order '{dish.name}': {diet_reason}. Your profile diet is '{profile.diet}'.",
            status_code=400,
            details={
                "dish_id": dish.id,
                "dish_veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "user_diet": profile.diet,
            },
        )
    conflicts = find_allergen_conflicts(profile.allergens, dish.allergens)
    if conflicts:
        raise DomainError(
            "ALLERGEN_VIOLATION",
            f"Cannot order '{dish.name}': contains restricted allergen(s): {', '.join(conflicts)}.",
            status_code=400,
            details={
                "dish_id": dish.id,
                "conflicting_allergens": conflicts,
                "dish_allergens": list(dish.allergens or []),
            },
        )


def serialize_cart(db: Session, cart: Cart, profile: UserProfile) -> dict[str, Any]:
    rows = db.execute(
        select(CartItem, Dish)
        .join(Dish, CartItem.dish_id == Dish.id)
        .where(CartItem.cart_id == cart.id)
        .order_by(CartItem.created_at.asc())
    ).all()

    restaurant: Restaurant | None = db.get(Restaurant, cart.restaurant_id) if cart.restaurant_id else None
    serialized_items: list[dict[str, Any]] = []
    subtotal = Decimal("0.00")
    max_prep = 0

    for ci, dish in rows:
        unit_price = money(dish.price)
        line_total = money(unit_price * ci.quantity)
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        serialized_items.append(
            {
                "id": ci.id,
                "dish_id": dish.id,
                "name": dish.name,
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "spice_level": dish.spice_level,
                "allergens": list(dish.allergens or []),
                "quantity": ci.quantity,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
                "prep_minutes": dish.prep_minutes,
            }
        )

    sub, delivery_fee, tax_amount = compute_totals(subtotal)
    total = money(sub + delivery_fee + tax_amount)
    budget = effective_budget_for_cart(cart, profile)
    budget_remaining = float(money(budget - total)) if budget is not None else None

    eta_info = None
    if restaurant and serialized_items:
        eta_info = estimate_delivery_eta(
            prep_minutes=max_prep,
            rest_lat=restaurant.lat,
            rest_lng=restaurant.lng,
            user_lat=profile.lat,
            user_lng=profile.lng,
            user_city=profile.city,
        )

    now = datetime.now(timezone.utc)
    active_conf = db.scalar(
        select(OrderConfirmation)
        .where(
            OrderConfirmation.cart_id == cart.id,
            OrderConfirmation.cart_version == cart.version,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .order_by(OrderConfirmation.created_at.desc())
    )

    return {
        "cart_id": cart.id,
        "cart_version": cart.version,
        "restaurant": (
            {
                "id": restaurant.id,
                "name": restaurant.name,
                "city": restaurant.city,
                "cuisine": restaurant.cuisine,
                "is_open": restaurant.is_open,
                "open_hours": restaurant.open_hours,
                "rating": restaurant.rating,
            }
            if restaurant
            else None
        ),
        "items": serialized_items,
        "item_count": sum(i["quantity"] for i in serialized_items),
        "subtotal": float(sub),
        "delivery_fee": float(delivery_fee),
        "tax_amount": float(tax_amount),
        "total_amount": float(total),
        "pricing_note": "Simulated pricing: ₹0 delivery fee and 0% tax."
        if delivery_fee == 0 and tax_amount == 0
        else None,
        "active_budget": float(budget) if budget is not None else None,
        "budget_source": (
            "active_order_budget"
            if cart.active_budget is not None
            else ("profile_default" if profile.default_budget is not None else None)
        ),
        "budget_remaining": budget_remaining,
        "estimated_eta_minutes": eta_info["eta_minutes"] if eta_info else None,
        "eta_source": eta_info["eta_source"] if eta_info else None,
        "requires_high_value_approval": total > get_settings().high_value_threshold,
        "has_valid_confirmation": active_conf is not None,
        "active_confirmation_id": active_conf.id if active_conf else None,
    }


def add_to_cart(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> dict[str, Any]:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 1 or quantity > 50:
        raise DomainError(
            "INVALID_QUANTITY",
            "Quantity must be a positive integer between 1 and 50.",
            status_code=422,
        )

    dish = db.get(Dish, dish_id.strip().upper())
    if not dish:
        raise DomainError(
            "DISH_NOT_FOUND",
            f"Dish '{dish_id}' does not exist.",
            status_code=404,
        )
    restaurant = db.get(Restaurant, dish.restaurant_id)
    if not restaurant:
        raise DomainError("RESTAURANT_NOT_FOUND", "Restaurant not found for dish.", status_code=404)

    # Guardrail check FIRST (before touching cart)
    validate_dish_safety(dish, restaurant, profile)

    cart = get_or_create_cart(db, user)

    if cart.restaurant_id and cart.restaurant_id != restaurant.id:
        existing_items = list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all())
        if existing_items:
            if not replace_cart:
                current_rest = db.get(Restaurant, cart.restaurant_id)
                raise DomainError(
                    "DIFFERENT_RESTAURANT_IN_CART",
                    (
                        f"Your cart currently has items from '{current_rest.name if current_rest else cart.restaurant_id}'. "
                        "Clear the cart or pass replace_cart=true to switch restaurants."
                    ),
                    status_code=409,
                    details={
                        "current_restaurant_id": cart.restaurant_id,
                        "new_restaurant_id": restaurant.id,
                    },
                )
            for item in existing_items:
                db.delete(item)
            db.flush()
            cart.restaurant_id = restaurant.id
    elif not cart.restaurant_id:
        cart.restaurant_id = restaurant.id

    existing_ci = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == dish.id)
    )
    server_price = money(dish.price)

    if existing_ci:
        new_qty = existing_ci.quantity + quantity
        if new_qty > 50:
            raise DomainError("INVALID_QUANTITY", "Maximum quantity per dish is 50.", status_code=422)
        existing_ci.quantity = new_qty
        existing_ci.unit_price_snapshot = server_price
    else:
        db.add(
            CartItem(
                cart_id=cart.id,
                dish_id=dish.id,
                quantity=quantity,
                unit_price_snapshot=server_price,
            )
        )

    cart.version += 1
    invalidate_pending_confirmations(db, cart)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile)


def update_cart_item(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    dish_id: str,
    quantity: int,
) -> dict[str, Any]:
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0 or quantity > 50:
        raise DomainError(
            "INVALID_QUANTITY",
            "Quantity must be an integer between 0 and 50 (0 removes the item).",
            status_code=422,
        )

    cart = get_or_create_cart(db, user)
    target_dish_id = dish_id.strip().upper()
    ci = db.scalar(
        select(CartItem).where(CartItem.cart_id == cart.id, CartItem.dish_id == target_dish_id)
    )
    if not ci:
        raise DomainError("CART_ITEM_NOT_FOUND", f"Dish '{dish_id}' is not in your cart.", status_code=404)

    if quantity == 0:
        db.delete(ci)
        db.flush()
        remaining = db.scalar(select(CartItem).where(CartItem.cart_id == cart.id))
        if not remaining:
            cart.restaurant_id = None
    else:
        dish = db.get(Dish, target_dish_id)
        rest = db.get(Restaurant, dish.restaurant_id) if dish else None
        if not dish or not rest:
            raise DomainError("DISH_NOT_FOUND", f"Dish '{dish_id}' no longer exists.", status_code=404)
        validate_dish_safety(dish, rest, profile)
        old_qty = ci.quantity
        unit_price = money(dish.price)
        if quantity > old_qty:
            active_budget = effective_budget_for_cart(cart, profile)
            if active_budget is not None:
                # Compute exact projected total across the whole cart before mutating anything
                other_rows = db.execute(
                    select(CartItem, Dish)
                    .join(Dish, CartItem.dish_id == Dish.id)
                    .where(CartItem.cart_id == cart.id, CartItem.dish_id != target_dish_id)
                ).all()
                other_sub = sum((money(d.price) * item.quantity for item, d in other_rows), Decimal("0.00"))
                proj_sub, proj_del, proj_tax = compute_totals(other_sub + (unit_price * quantity))
                proj_total = money(proj_sub + proj_del + proj_tax)
                if proj_total > active_budget:
                    exceeded = money(proj_total - active_budget)
                    raise DomainError(
                        "BUDGET_EXCEEDED",
                        (
                            f"Updating '{dish.name}' ({dish.id}) from {old_qty} to {quantity} "
                            f"would bring the total to ₹{proj_total:.2f} "
                            f"({quantity} × ₹{unit_price:.2f} for this item), which exceeds your "
                            f"active budget of ₹{active_budget:.2f} by ₹{exceeded:.2f}. "
                            f"Your existing cart was kept unchanged."
                        ),
                        status_code=400,
                        details={
                            "dish_id": dish.id,
                            "dish_name": dish.name,
                            "restaurant_id": rest.id,
                            "current_quantity": old_qty,
                            "requested_quantity": quantity,
                            "unit_price": float(unit_price),
                            "projected_total": float(proj_total),
                            "active_budget": float(active_budget),
                            "exceeded_by": float(exceeded),
                            "cart_preserved": True,
                        },
                    )
        ci.quantity = quantity
        ci.unit_price_snapshot = unit_price

    cart.version += 1
    invalidate_pending_confirmations(db, cart)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile)


def remove_from_cart(db: Session, user: User, profile: UserProfile, *, dish_id: str) -> dict[str, Any]:
    return update_cart_item(db, user, profile, dish_id=dish_id, quantity=0)


def clear_cart(db: Session, user: User, profile: UserProfile) -> dict[str, Any]:
    cart = get_or_create_cart(db, user)
    items = list(db.scalars(select(CartItem).where(CartItem.cart_id == cart.id)).all())
    for ci in items:
        db.delete(ci)
    cart.restaurant_id = None
    cart.version += 1
    invalidate_pending_confirmations(db, cart)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile)


def set_active_budget(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    budget: Decimal | None,
) -> dict[str, Any]:
    if budget is not None and budget <= 0:
        raise DomainError("INVALID_BUDGET", "Budget must be strictly greater than zero.", status_code=422)
    cart = get_or_create_cart(db, user)
    cart.active_budget = money(budget) if budget is not None else None
    cart.version += 1
    invalidate_pending_confirmations(db, cart)
    db.commit()
    db.refresh(cart)
    return serialize_cart(db, cart, profile)
