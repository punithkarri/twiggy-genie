"""Order preview, confirmation token flow, atomic placement, tracking, cancellation, and memory."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.auth.security import generate_confirmation_id, generate_order_id
from app.config import get_settings
from app.guardrails.errors import DomainError
from app.models import (
    CartItem,
    Dish,
    Order,
    OrderConfirmation,
    OrderItem,
    OrderStatusEvent,
    Restaurant,
    User,
    UserPreferenceMemory,
    UserProfile,
)
from app.services.cart_service import (
    compute_cart_fingerprint,
    compute_totals,
    effective_budget_for_cart,
    get_or_create_cart,
    invalidate_pending_confirmations,
    money,
    validate_dish_safety,
)
from app.services.eta import estimate_delivery_eta
from app.simulator.lifecycle import can_cancel_order, sync_order_lifecycle


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _load_validated_cart_snapshot(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    budget_override: Decimal | None = None,
) -> dict[str, Any]:
    cart = get_or_create_cart(db, user)
    rows = list(
        db.execute(
            select(CartItem, Dish)
            .join(Dish, CartItem.dish_id == Dish.id)
            .where(CartItem.cart_id == cart.id)
            .order_by(CartItem.created_at.asc())
        ).all()
    )
    if not rows:
        raise DomainError("EMPTY_CART", "Your cart is empty. Add at least one dish before previewing.", status_code=400)

    restaurant_ids = {dish.restaurant_id for _, dish in rows}
    if len(restaurant_ids) > 1:
        raise DomainError(
            "MULTIPLE_RESTAURANTS_IN_CART",
            "Cart contains items from multiple restaurants. Keep items from one restaurant only.",
            status_code=400,
        )

    rest_id = next(iter(restaurant_ids))
    restaurant = db.get(Restaurant, rest_id)
    if not restaurant:
        raise DomainError("RESTAURANT_NOT_FOUND", "Restaurant no longer exists.", status_code=404)

    subtotal = Decimal("0.00")
    max_prep = 0
    items_summary: list[dict[str, Any]] = []
    for ci, dish in rows:
        if ci.quantity < 1:
            raise DomainError("INVALID_QUANTITY", "Cart contains an invalid quantity.", status_code=400)
        validate_dish_safety(dish, restaurant, profile)
        unit_price = money(dish.price)
        line_total = money(unit_price * ci.quantity)
        subtotal += line_total
        max_prep = max(max_prep, dish.prep_minutes)
        items_summary.append(
            {
                "dish_id": dish.id,
                "name": dish.name,
                "quantity": ci.quantity,
                "unit_price": float(unit_price),
                "line_total": float(line_total),
                "veg_type": dish.veg_type,
                "jain_friendly": dish.jain_friendly,
                "allergens": list(dish.allergens or []),
            }
        )

    sub, delivery_fee, tax_amount = compute_totals(subtotal)
    total = money(sub + delivery_fee + tax_amount)

    active_budget = (
        money(budget_override)
        if budget_override is not None
        else effective_budget_for_cart(cart, profile)
    )
    if active_budget is not None and total > active_budget:
        raise DomainError(
            "BUDGET_EXCEEDED",
            (
                f"Order total ₹{total:.2f} exceeds your active budget of ₹{active_budget:.2f} "
                f"by ₹{(total - active_budget):.2f}. Remove items or explicitly approve a higher budget."
            ),
            status_code=400,
            details={
                "total_amount": float(total),
                "active_budget": float(active_budget),
                "exceeded_by": float(money(total - active_budget)),
            },
        )

    eta = estimate_delivery_eta(
        prep_minutes=max_prep,
        rest_lat=restaurant.lat,
        rest_lng=restaurant.lng,
        user_lat=profile.lat,
        user_lng=profile.lng,
        user_city=profile.city,
    )
    delivery_address = profile.address or f"Central Area, {profile.city}"
    fingerprint = compute_cart_fingerprint(cart, rows, total, delivery_address)

    return {
        "cart": cart,
        "rows": rows,
        "restaurant": restaurant,
        "items_summary": items_summary,
        "subtotal": sub,
        "delivery_fee": delivery_fee,
        "tax_amount": tax_amount,
        "total_amount": total,
        "active_budget": active_budget,
        "eta": eta,
        "delivery_address": delivery_address,
        "delivery_city": profile.city,
        "fingerprint": fingerprint,
    }


def preview_order(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    active_budget: Decimal | None = None,
) -> dict[str, Any]:
    """Validate cart, compute authoritative total, and issue a single-use confirmation ID."""
    settings = get_settings()
    snap = _load_validated_cart_snapshot(db, user, profile, budget_override=active_budget)
    cart = snap["cart"]

    # Invalidate older previews for this cart before issuing a fresh one
    invalidate_pending_confirmations(db, cart)

    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(seconds=settings.confirmation_ttl_seconds)
    conf_id = generate_confirmation_id()
    requires_high_value = snap["total_amount"] > settings.high_value_threshold

    confirmation = OrderConfirmation(
        id=conf_id,
        user_id=user.id,
        cart_id=cart.id,
        restaurant_id=snap["restaurant"].id,
        cart_version=cart.version,
        cart_fingerprint=snap["fingerprint"],
        subtotal=snap["subtotal"],
        delivery_fee=snap["delivery_fee"],
        tax_amount=snap["tax_amount"],
        total_amount=snap["total_amount"],
        delivery_address=snap["delivery_address"],
        delivery_city=snap["delivery_city"],
        estimated_eta_minutes=int(snap["eta"]["eta_minutes"]),
        requires_high_value_approval=requires_high_value,
        high_value_approved=False,
        expires_at=expires_at,
        created_at=now,
    )
    db.add(confirmation)
    db.commit()

    return {
        "confirmation_id": conf_id,
        "status": "AWAITING_CONFIRMATION",
        "expires_at": expires_at.isoformat(),
        "ttl_seconds": settings.confirmation_ttl_seconds,
        "cart_version": cart.version,
        "restaurant": {
            "id": snap["restaurant"].id,
            "name": snap["restaurant"].name,
            "city": snap["restaurant"].city,
            "cuisine": snap["restaurant"].cuisine,
        },
        "items": snap["items_summary"],
        "subtotal": float(snap["subtotal"]),
        "delivery_fee": float(snap["delivery_fee"]),
        "tax_amount": float(snap["tax_amount"]),
        "total_amount": float(snap["total_amount"]),
        "active_budget": float(snap["active_budget"]) if snap["active_budget"] is not None else None,
        "delivery_address": snap["delivery_address"],
        "delivery_city": snap["delivery_city"],
        "estimated_eta_minutes": int(snap["eta"]["eta_minutes"]),
        "eta_source": snap["eta"]["eta_source"],
        "requires_high_value_approval": requires_high_value,
        "high_value_threshold": float(settings.high_value_threshold),
        "high_value_approved": False,
        "next_step": (
            f"Order total ₹{snap['total_amount']:.2f} exceeds ₹{settings.high_value_threshold:.2f}. "
            "Ask the user for explicit high-value approval, call confirm_high_value_order, then call place_order."
            if requires_high_value
            else "Show this order summary to the user and obtain explicit confirmation before calling place_order."
        ),
    }


def confirm_high_value_order(
    db: Session,
    user: User,
    *,
    confirmation_id: str,
) -> dict[str, Any]:
    """Second explicit approval required in backend state for orders strictly above ₹2,000."""
    if not confirmation_id or not confirmation_id.strip():
        raise DomainError("MISSING_CONFIRMATION_ID", "confirmation_id is required.", status_code=400)

    conf = db.get(OrderConfirmation, confirmation_id.strip())
    if not conf or conf.user_id != user.id:
        raise DomainError("CONFIRMATION_NOT_FOUND", "Confirmation ID not found for this user.", status_code=404)
    if conf.consumed_at is not None:
        raise DomainError("CONFIRMATION_ALREADY_USED", "This confirmation ID has already been used.", status_code=409)
    if conf.invalidated_at is not None:
        raise DomainError("CONFIRMATION_INVALIDATED", "Cart changed after preview; please call preview_order again.", status_code=409)
    if _as_utc(conf.expires_at) <= datetime.now(timezone.utc):
        raise DomainError("CONFIRMATION_EXPIRED", "Confirmation ID expired; please call preview_order again.", status_code=409)
    if not conf.requires_high_value_approval:
        raise DomainError(
            "HIGH_VALUE_APPROVAL_NOT_REQUIRED",
            "This order does not exceed the high-value threshold.",
            status_code=400,
        )

    conf.high_value_approved = True
    conf.high_value_approved_at = datetime.now(timezone.utc)
    db.commit()
    return {
        "confirmation_id": conf.id,
        "requires_high_value_approval": conf.requires_high_value_approval,
        "high_value_approved": True,
        "total_amount": float(conf.total_amount),
        "message": "High-value order explicitly approved. You may now call place_order.",
    }


def place_order(
    db: Session,
    user: User,
    profile: UserProfile,
    *,
    confirmation_id: str | None,
) -> dict[str, Any]:
    """Atomically verify & consume confirmation ID, revalidate everything, and create order."""
    if not confirmation_id or not str(confirmation_id).strip():
        raise DomainError(
            "MISSING_CONFIRMATION_ID",
            "A valid confirmation_id from preview_order is required before placing an order.",
            status_code=400,
        )

    cid = str(confirmation_id).strip()
    conf = db.get(OrderConfirmation, cid)
    if not conf:
        raise DomainError(
            "CONFIRMATION_NOT_FOUND",
            "Invalid confirmation_id. Call preview_order to obtain a valid confirmation ID.",
            status_code=404,
        )
    if conf.user_id != user.id:
        # Prevent cross-user confirmation usage & leakage
        raise DomainError(
            "CONFIRMATION_NOT_FOUND",
            "Invalid confirmation_id for this authenticated user.",
            status_code=403,
        )
    if conf.consumed_at is not None:
        raise DomainError(
            "CONFIRMATION_ALREADY_USED",
            "This confirmation_id has already been consumed. Duplicate orders are not allowed.",
            status_code=409,
        )
    if conf.invalidated_at is not None:
        raise DomainError(
            "CART_MODIFIED",
            "Your cart changed after preview_order. Please call preview_order again.",
            status_code=409,
        )

    now = datetime.now(timezone.utc)
    if _as_utc(conf.expires_at) <= now:
        raise DomainError(
            "CONFIRMATION_EXPIRED",
            "This confirmation_id has expired. Please call preview_order again.",
            status_code=409,
        )

    if conf.requires_high_value_approval and not conf.high_value_approved:
        raise DomainError(
            "HIGH_VALUE_APPROVAL_REQUIRED",
            (
                f"Orders above ₹{get_settings().high_value_threshold:.2f} (this order is ₹{conf.total_amount:.2f}) "
                "require a second explicit confirmation via confirm_high_value_order before placement."
            ),
            status_code=403,
            details={"total_amount": float(conf.total_amount), "confirmation_id": cid},
        )

    # Revalidate current cart state, prices, restaurant open status, diet, allergens, and fingerprint
    snap = _load_validated_cart_snapshot(db, user, profile)
    cart = snap["cart"]
    if cart.id != conf.cart_id or cart.version != conf.cart_version or snap["fingerprint"] != conf.cart_fingerprint:
        conf.invalidated_at = now
        db.commit()
        raise DomainError(
            "CART_MODIFIED",
            "Cart, prices, or delivery address changed since preview_order. Please preview again.",
            status_code=409,
        )

    # Atomic single-use consumption guard (prevents concurrent replay / double-submit!)
    # synchronize_session=False avoids SQLAlchemy Python-side naive/aware datetime comparison on SQLite.
    result = db.execute(
        update(OrderConfirmation)
        .where(
            OrderConfirmation.id == cid,
            OrderConfirmation.user_id == user.id,
            OrderConfirmation.consumed_at.is_(None),
            OrderConfirmation.invalidated_at.is_(None),
            OrderConfirmation.expires_at > now,
        )
        .values(consumed_at=now)
        .execution_options(synchronize_session=False)
    )
    if result.rowcount != 1:
        db.rollback()
        raise DomainError(
            "CONFIRMATION_ALREADY_USED",
            "Confirmation could not be consumed atomically (already used or expired).",
            status_code=409,
        )
    db.expire(conf)

    order_id = generate_order_id()
    order = Order(
        id=order_id,
        user_id=user.id,
        restaurant_id=snap["restaurant"].id,
        confirmation_id=cid,
        status="PLACED",
        delivery_address=snap["delivery_address"],
        delivery_city=snap["delivery_city"],
        estimated_eta_minutes=int(snap["eta"]["eta_minutes"]),
        subtotal=snap["subtotal"],
        delivery_fee=snap["delivery_fee"],
        tax_amount=snap["tax_amount"],
        total_amount=snap["total_amount"],
        placed_at=now,
        updated_at=now,
    )
    db.add(order)
    db.flush()

    for ci, dish in snap["rows"]:
        unit_price = money(dish.price)
        line_total = money(unit_price * ci.quantity)
        db.add(
            OrderItem(
                order_id=order.id,
                dish_id=dish.id,
                dish_name_snapshot=dish.name,
                unit_price=unit_price,
                quantity=ci.quantity,
                line_total=line_total,
            )
        )
        # Update per-user isolated preference memory (G2)
        mem = db.scalar(
            select(UserPreferenceMemory).where(
                UserPreferenceMemory.user_id == user.id,
                UserPreferenceMemory.dish_id == dish.id,
            )
        )
        if mem:
            mem.order_count += ci.quantity
            mem.last_ordered_at = now
        else:
            db.add(
                UserPreferenceMemory(
                    user_id=user.id,
                    dish_id=dish.id,
                    dish_name=dish.name,
                    restaurant_id=snap["restaurant"].id,
                    cuisine=snap["restaurant"].cuisine,
                    order_count=ci.quantity,
                    last_ordered_at=now,
                )
            )
        db.delete(ci)

    db.add(
        OrderStatusEvent(
            order_id=order.id,
            status="PLACED",
            note="Order placed successfully.",
            occurred_at=now,
        )
    )

    cart.restaurant_id = None
    cart.version += 1
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def serialize_order(db: Session, order: Order) -> dict[str, Any]:
    rest = db.get(Restaurant, order.restaurant_id)
    return {
        "order_id": order.id,
        "status": order.status,
        "can_cancel": can_cancel_order(order.status),
        "restaurant": (
            {
                "id": rest.id,
                "name": rest.name,
                "city": rest.city,
                "cuisine": rest.cuisine,
            }
            if rest
            else {"id": order.restaurant_id, "name": order.restaurant_id}
        ),
        "items": [
            {
                "dish_id": item.dish_id,
                "name": item.dish_name_snapshot,
                "quantity": item.quantity,
                "unit_price": float(item.unit_price),
                "line_total": float(item.line_total),
            }
            for item in order.items
        ],
        "subtotal": float(order.subtotal),
        "delivery_fee": float(order.delivery_fee),
        "tax_amount": float(order.tax_amount),
        "total_amount": float(order.total_amount),
        "delivery_address": order.delivery_address,
        "delivery_city": order.delivery_city,
        "estimated_eta_minutes": order.estimated_eta_minutes,
        "placed_at": _as_utc(order.placed_at).isoformat(),
        "cancelled_at": _as_utc(order.cancelled_at).isoformat() if order.cancelled_at else None,
        "cancel_reason": order.cancel_reason,
        "events": [
            {
                "status": ev.status,
                "note": ev.note,
                "occurred_at": _as_utc(ev.occurred_at).isoformat(),
            }
            for ev in sorted(order.events, key=lambda e: _as_utc(e.occurred_at))
        ],
    }


def track_order(db: Session, user: User, *, order_id: str) -> dict[str, Any]:
    order = db.get(Order, order_id.strip().upper())
    if not order or order.user_id != user.id:
        raise DomainError("ORDER_NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    sync_order_lifecycle(db, order)
    return serialize_order(db, order)


def cancel_order(
    db: Session,
    user: User,
    *,
    order_id: str,
    reason: str | None = None,
) -> dict[str, Any]:
    order = db.get(Order, order_id.strip().upper())
    if not order or order.user_id != user.id:
        raise DomainError("ORDER_NOT_FOUND", f"Order '{order_id}' not found.", status_code=404)
    sync_order_lifecycle(db, order)
    if not can_cancel_order(order.status):
        raise DomainError(
            "ORDER_NOT_CANCELLABLE",
            f"Order '{order.id}' cannot be cancelled while in status '{order.status}'. "
            "Cancellation is only allowed in PLACED or ACCEPTED states.",
            status_code=409,
            details={"status": order.status},
        )
    now = datetime.now(timezone.utc)
    order.status = "CANCELLED"
    order.cancelled_at = now
    order.cancel_reason = (reason or "Cancelled by user").strip()[:300]
    order.updated_at = now
    db.add(
        OrderStatusEvent(
            order_id=order.id,
            status="CANCELLED",
            note=order.cancel_reason,
            occurred_at=now,
        )
    )
    db.commit()
    db.refresh(order)
    return serialize_order(db, order)


def list_user_orders(db: Session, user: User) -> list[dict[str, Any]]:
    orders = list(
        db.scalars(
            select(Order)
            .where(Order.user_id == user.id)
            .order_by(Order.placed_at.desc())
            .limit(50)
        ).all()
    )
    for o in orders:
        sync_order_lifecycle(db, o)
    return [serialize_order(db, o) for o in orders]


def get_safe_favorite_suggestions(
    db: Session,
    user: User,
    profile: UserProfile,
    limit: int = 5,
) -> list[dict[str, Any]]:
    """Return past ordered dishes filtered strictly through CURRENT diet & allergen rules."""
    memories = list(
        db.scalars(
            select(UserPreferenceMemory)
            .where(UserPreferenceMemory.user_id == user.id)
            .order_by(UserPreferenceMemory.order_count.desc(), UserPreferenceMemory.last_ordered_at.desc())
            .limit(20)
        ).all()
    )
    safe: list[dict[str, Any]] = []
    for mem in memories:
        dish = db.get(Dish, mem.dish_id)
        rest = db.get(Restaurant, mem.restaurant_id)
        if not dish or not rest or not rest.is_open or not dish.is_available:
            continue
        try:
            validate_dish_safety(dish, rest, profile)
        except DomainError:
            # Never allow preference memory to override current allergies or diet!
            continue
        safe.append(
            {
                "dish_id": dish.id,
                "dish_name": dish.name,
                "restaurant_id": rest.id,
                "restaurant_name": rest.name,
                "cuisine": rest.cuisine,
                "price": float(dish.price),
                "order_count": mem.order_count,
            }
        )
        if len(safe) >= limit:
            break
    return safe
