"""Restart-safe order lifecycle simulator driven by persisted timestamps."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Order, OrderStatusEvent

VALID_TRANSITIONS: dict[str, set[str]] = {
    "PLACED": {"ACCEPTED", "CANCELLED"},
    "ACCEPTED": {"PREPARING", "CANCELLED"},
    "PREPARING": {"OUT_FOR_DELIVERY"},
    "OUT_FOR_DELIVERY": {"DELIVERED"},
    "DELIVERED": set(),
    "CANCELLED": set(),
}

CANCELLABLE_STATUSES: frozenset[str] = frozenset({"PLACED", "ACCEPTED"})

PROGRESSION_NOTES: dict[str, str] = {
    "ACCEPTED": "Restaurant accepted your order.",
    "PREPARING": "Kitchen is preparing your food fresh.",
    "OUT_FOR_DELIVERY": "Delivery partner picked up your order and is on the way.",
    "DELIVERED": "Order delivered. Enjoy your meal!",
}

ORDERED_STAGES: list[str] = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def is_valid_transition(current_status: str, next_status: str) -> bool:
    return next_status in VALID_TRANSITIONS.get(current_status, set())


def can_cancel_order(status: str) -> bool:
    return status in CANCELLABLE_STATUSES


def sync_order_lifecycle(db: Session, order: Order, now: datetime | None = None) -> Order:
    """Advance order deterministically from elapsed time since placed_at and persist events.

    Because transitions depend purely on persisted placed_at, lifecycle state survives restarts.
    """
    if order.status in ("DELIVERED", "CANCELLED"):
        return order

    settings = get_settings()
    current_time = _as_utc(now or datetime.now(timezone.utc))
    placed_at = _as_utc(order.placed_at)
    elapsed = (current_time - placed_at).total_seconds()

    milestones: list[tuple[str, int]] = [
        ("ACCEPTED", settings.sim_accepted_after_seconds),
        ("PREPARING", settings.sim_preparing_after_seconds),
        ("OUT_FOR_DELIVERY", settings.sim_out_for_delivery_after_seconds),
        ("DELIVERED", settings.sim_delivered_after_seconds),
    ]

    existing_statuses = {ev.status for ev in order.events}
    changed = False

    for target_status, threshold_sec in milestones:
        if elapsed < threshold_sec:
            break
        if ORDERED_STAGES.index(target_status) <= ORDERED_STAGES.index(order.status):
            continue
        if not is_valid_transition(order.status, target_status):
            continue
        occurred = placed_at + timedelta(seconds=threshold_sec)
        order.status = target_status
        order.updated_at = occurred
        if target_status not in existing_statuses:
            db.add(
                OrderStatusEvent(
                    order_id=order.id,
                    status=target_status,
                    note=PROGRESSION_NOTES[target_status],
                    occurred_at=occurred,
                )
            )
            existing_statuses.add(target_status)
        changed = True

    if changed:
        db.commit()
        db.refresh(order)
    return order
