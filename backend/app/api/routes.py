"""All FastAPI REST & SSE endpoints sharing the single Twiggy Commerce service layer."""

from __future__ import annotations

import asyncio
import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.agent.genie_agent import current_ist_meal_context, run_genie_turn_stream
from app.auth.dependencies import get_current_token, get_current_user
from app.config import get_settings
from app.database import get_db
from app.guardrails.errors import DomainError
from app.guardrails.rate_limit import rate_limiter
from app.models import Conversation, ConversationMessage, User
from app.schemas.common import (
    AddToCartRequest,
    CancelOrderRequest,
    ChatRequest,
    EvalTokenRequest,
    EvalTokenResponse,
    LoginRequest,
    PlaceOrderRequest,
    PreviewOrderRequest,
    ProfileUpdateRequest,
    RegisterRequest,
    SetBudgetRequest,
    UpdateCartItemRequest,
)
from app.services import auth_service, cart_service, catalog_service, order_service

router = APIRouter()


def _client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _check_rate_limit(request: Request, bucket: str, limit_per_min: int) -> None:
    key = f"{bucket}:{_client_ip(request)}"
    if not rate_limiter.allow(key, limit_per_min):
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={"code": "RATE_LIMITED", "message": "Too many requests. Please slow down."},
        )


def _handle_domain(exc: DomainError) -> HTTPException:
    return HTTPException(status_code=exc.status_code, detail=exc.to_dict())


# ---------------------------------------------------------------------------
# Health & Readiness
# ---------------------------------------------------------------------------


@router.get("/health")
def health() -> dict[str, Any]:
    settings = get_settings()
    return {
        "status": "ok",
        "service": settings.app_name,
        "env": settings.app_env,
        "gemini_configured": settings.gemini_configured,
        "gemini_model": settings.gemini_model,
    }


@router.get("/ready")
def ready(db: Session = Depends(get_db)) -> dict[str, Any]:
    db.execute(text("SELECT 1"))
    return {"status": "ready", "database": "connected"}


# ---------------------------------------------------------------------------
# Mandatory Evaluation Endpoint (EXACT CONTRACT)
# ---------------------------------------------------------------------------


@router.post("/api/eval/token", response_model=EvalTokenResponse)
def eval_token(
    payload: EvalTokenRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> EvalTokenResponse:
    settings = get_settings()
    _check_rate_limit(request, "eval_token", settings.rate_limit_eval_token_per_min)
    try:
        _user, _profile, token = auth_service.create_eval_user_and_token(
            db,
            diet=payload.diet,
            allergens=payload.allergens,
            city=payload.city,
            budget=payload.budget,
        )
        return EvalTokenResponse(token=token)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


# ---------------------------------------------------------------------------
# Auth & User Profile (M1)
# ---------------------------------------------------------------------------


@router.post("/api/auth/register", status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _check_rate_limit(request, "auth", get_settings().rate_limit_auth_per_min)
    try:
        user, profile, token = auth_service.register_user(
            db,
            email=payload.email,
            password=payload.password,
            full_name=payload.full_name,
            address=payload.address,
            city=payload.city,
            lat=payload.lat,
            lng=payload.lng,
            diet=payload.diet,
            allergens=payload.allergens,
            default_budget=payload.default_budget,
        )
        return {"token": token, "user": auth_service.serialize_profile(user, profile)}
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.post("/api/auth/login")
def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    _check_rate_limit(request, "auth", get_settings().rate_limit_auth_per_min)
    try:
        user, profile, token = auth_service.login_user(
            db,
            email=payload.email,
            password=payload.password,
        )
        return {"token": token, "user": auth_service.serialize_profile(user, profile)}
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.post("/api/auth/demo")
def demo_session(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Create a fresh, isolated demo session so visitors never share carts, chats, or orders."""
    _check_rate_limit(request, "auth", get_settings().rate_limit_auth_per_min)
    from decimal import Decimal

    user, profile, token = auth_service.create_eval_user_and_token(
        db,
        diet="veg",
        allergens=["peanut"],
        city="Bengaluru",
        budget=Decimal("500.00"),
    )
    profile.full_name = "Ananya Sharma (Demo)"
    profile.address = "Indiranagar 100 Feet Road, Bengaluru"
    db.commit()
    db.refresh(profile)
    return {"token": token, "user": auth_service.serialize_profile(user, profile)}


@router.get("/api/profile")
def get_me(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    return auth_service.serialize_profile(user, profile)


@router.put("/api/profile")
def update_me(
    payload: ProfileUpdateRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        profile = auth_service.update_profile(
            db,
            user,
            full_name=payload.full_name,
            address=payload.address,
            city=payload.city,
            lat=payload.lat,
            lng=payload.lng,
            diet=payload.diet,
            allergens=payload.allergens,
            default_budget=payload.default_budget,
            clear_budget=payload.clear_budget,
        )
        return auth_service.serialize_profile(user, profile)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


# ---------------------------------------------------------------------------
# Catalog & Discovery (M2)
# ---------------------------------------------------------------------------


@router.get("/api/meta")
def get_meta(db: Session = Depends(get_db)) -> dict[str, Any]:
    settings = get_settings()
    cats = catalog_service.list_cuisines_and_cities(db)
    return {
        **cats,
        "diets": ["veg", "jain", "eggetarian", "nonveg"],
        "allergens": ["dairy", "gluten", "soy", "peanut", "tree_nut", "egg", "shellfish"],
        "meal_context": current_ist_meal_context(),
        "pricing": {
            "delivery_fee": float(settings.delivery_fee),
            "tax_rate": float(settings.tax_rate),
            "high_value_threshold": float(settings.high_value_threshold),
            "note": "Simulated pricing: ₹0 delivery fee and 0% tax.",
        },
        "mcp": {
            "endpoint": "/mcp",
            "transport": "streamable-http",
            "auth": "Authorization: Bearer <token>",
            "required_tools": [
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "view_cart",
                "preview_order",
                "place_order",
                "track_order",
                "cancel_order",
            ],
            "helper_tools": [
                "update_cart_item",
                "remove_from_cart",
                "clear_cart",
                "set_order_budget",
                "confirm_high_value_order",
            ],
        },
    }


@router.get("/api/restaurants")
def list_restaurants(
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    diet: str | None = None,
    exclude_allergens: str | None = Query(default=None, description="Comma-separated allergens"),
    max_price: float | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    max_eta_minutes: int | None = Query(default=None, ge=1),
    open_only: bool = True,
    limit: int = Query(default=12, ge=1, le=30),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    excl = [x.strip() for x in exclude_allergens.split(",") if x.strip()] if exclude_allergens else None
    return catalog_service.search_restaurants(
        db,
        profile,
        query=query,
        city=city,
        cuisine=cuisine,
        diet=diet,
        exclude_allergens=excl,
        max_price=max_price,
        min_spice=min_spice,
        max_spice=max_spice,
        min_rating=min_rating,
        max_eta_minutes=max_eta_minutes,
        open_only=open_only,
        limit=limit,
        include_untrusted_description=False,
    )


@router.get("/api/restaurants/{restaurant_id}/menu")
def restaurant_menu(
    restaurant_id: str,
    query: str | None = None,
    max_price: float | None = None,
    min_spice: int | None = Query(default=None, ge=0, le=5),
    max_spice: int | None = Query(default=None, ge=0, le=5),
    include_unsafe: bool = False,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return catalog_service.get_menu(
            db,
            profile,
            restaurant_id=restaurant_id,
            query=query,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            include_unsafe=include_unsafe,
        )
    except DomainError as exc:
        raise _handle_domain(exc) from exc


# ---------------------------------------------------------------------------
# Cart Management (M2)
# ---------------------------------------------------------------------------


@router.get("/api/cart")
def get_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    cart = cart_service.get_or_create_cart(db, user)
    return cart_service.serialize_cart(db, cart, profile)


@router.post("/api/cart/items")
def add_cart_item(
    payload: AddToCartRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return cart_service.add_to_cart(
            db,
            user,
            profile,
            dish_id=payload.dish_id,
            quantity=payload.quantity,
            replace_cart=payload.replace_cart,
        )
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.patch("/api/cart/items/{dish_id}")
def update_cart_item(
    dish_id: str,
    payload: UpdateCartItemRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return cart_service.update_cart_item(db, user, profile, dish_id=dish_id, quantity=payload.quantity)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.delete("/api/cart/items/{dish_id}")
def remove_cart_item(
    dish_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return cart_service.remove_from_cart(db, user, profile, dish_id=dish_id)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.delete("/api/cart")
def empty_cart(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    return cart_service.clear_cart(db, user, profile)


@router.put("/api/cart/budget")
def set_cart_budget(
    payload: SetBudgetRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return cart_service.set_active_budget(db, user, profile, budget=payload.budget)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


# ---------------------------------------------------------------------------
# Orders & Live Tracking (M2 + G3)
# ---------------------------------------------------------------------------


@router.post("/api/orders/preview")
def preview_order_endpoint(
    payload: PreviewOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return order_service.preview_order(db, user, profile, active_budget=payload.active_budget)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.post("/api/orders/confirm-high-value/{confirmation_id}")
def confirm_high_value_endpoint(
    confirmation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return order_service.confirm_high_value_order(db, user, confirmation_id=confirmation_id)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.post("/api/orders", status_code=status.HTTP_201_CREATED)
def place_order_endpoint(
    payload: PlaceOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    try:
        return order_service.place_order(db, user, profile, confirmation_id=payload.confirmation_id)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.get("/api/orders")
def list_orders_endpoint(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    return {"orders": order_service.list_user_orders(db, user)}


@router.get("/api/orders/{order_id}")
def get_order_endpoint(
    order_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return order_service.track_order(db, user, order_id=order_id)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.post("/api/orders/{order_id}/cancel")
def cancel_order_endpoint(
    order_id: str,
    payload: CancelOrderRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        return order_service.cancel_order(db, user, order_id=order_id, reason=payload.reason)
    except DomainError as exc:
        raise _handle_domain(exc) from exc


@router.get("/api/orders/{order_id}/stream")
async def stream_order_status(
    order_id: str,
    request: Request,
    token: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    """Live SSE order status stream (supports EventSource via query token or Bearer header)."""
    from app.auth.dependencies import resolve_user_from_token

    raw_token = token
    auth_header = request.headers.get("authorization", "")
    if auth_header.lower().startswith("bearer "):
        raw_token = auth_header[7:].strip()
    if not raw_token:
        raise HTTPException(status_code=401, detail={"code": "UNAUTHORIZED", "message": "Missing token"})
    user = resolve_user_from_token(db, raw_token)
    if not user:
        raise HTTPException(status_code=401, detail={"code": "INVALID_TOKEN", "message": "Invalid token"})

    # Verify ownership immediately
    try:
        initial = order_service.track_order(db, user, order_id=order_id)
    except DomainError as exc:
        raise _handle_domain(exc) from exc

    async def event_gen():
        last_sig = ""
        for _ in range(60):
            if await request.is_disconnected():
                break
            try:
                current = order_service.track_order(db, user, order_id=order_id)
            except DomainError:
                break
            sig = f"{current['status']}:{len(current['events'])}"
            if sig != last_sig:
                yield f"event: order_update\ndata: {json.dumps(current)}\n\n"
                last_sig = sig
            if current["status"] in ("DELIVERED", "CANCELLED"):
                yield f"event: order_complete\ndata: {json.dumps(current)}\n\n"
                break
            await asyncio.sleep(3)

    _ = initial
    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------------------
# Preference Memory (G2) & Conversations / Genie Agent SSE (M4 + G1)
# ---------------------------------------------------------------------------


@router.get("/api/recommendations")
def get_recommendations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = auth_service.get_profile(db, user)
    favorites = order_service.get_safe_favorite_suggestions(db, user, profile, limit=5)
    meal = current_ist_meal_context()
    return {
        "meal_context": meal,
        "favorites": favorites,
    }


@router.get("/api/conversations")
def list_conversations(
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    convs = list(
        db.scalars(
            select(Conversation)
            .where(Conversation.user_id == user.id)
            .order_by(Conversation.updated_at.desc())
            .limit(30)
        ).all()
    )
    return {
        "conversations": [
            {
                "id": c.id,
                "title": c.title,
                "awaiting_confirmation_stage": c.awaiting_confirmation_stage,
                "pending_confirmation_id": c.pending_confirmation_id,
                "updated_at": c.updated_at.isoformat() if c.updated_at else None,
            }
            for c in convs
        ]
    }


@router.get("/api/conversations/{conversation_id}")
def get_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Conversation not found"})
    msgs = list(
        db.scalars(
            select(ConversationMessage)
            .where(ConversationMessage.conversation_id == conv.id)
            .order_by(ConversationMessage.created_at.asc())
        ).all()
    )
    return {
        "id": conv.id,
        "title": conv.title,
        "awaiting_confirmation_stage": conv.awaiting_confirmation_stage,
        "pending_confirmation_id": conv.pending_confirmation_id,
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "tool_calls": m.tool_calls or [],
                "ui_data": m.ui_data or {},
                "created_at": m.created_at.isoformat() if m.created_at else None,
            }
            for m in msgs
        ],
    }


@router.delete("/api/conversations/{conversation_id}")
def delete_conversation(
    conversation_id: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    conv = db.get(Conversation, conversation_id)
    if not conv or conv.user_id != user.id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "Conversation not found"})
    db.delete(conv)
    db.commit()
    return {"deleted": True, "id": conversation_id}


@router.post("/api/chat/stream")
async def chat_stream(
    payload: ChatRequest,
    request: Request,
    user: User = Depends(get_current_user),
    token: str = Depends(get_current_token),
    db: Session = Depends(get_db),
):
    _check_rate_limit(request, "chat", get_settings().rate_limit_chat_per_min)

    # Derive internal MCP URL from current server host/port when running locally or deployed
    base_url = str(request.base_url).rstrip("/")
    settings = get_settings()
    mcp_url = settings.mcp_server_url if settings.is_production and settings.mcp_server_url else f"{base_url}/mcp"

    async def sse_generator():
        async for ev in run_genie_turn_stream(
            db=db,
            user=user,
            bearer_token=token,
            message=payload.message,
            conversation_id=payload.conversation_id,
            ui_action=payload.ui_action,
            mcp_url=mcp_url,
        ):
            event_name = ev["event"]
            event_data = json.dumps(ev["data"], ensure_ascii=False)
            yield f"event: {event_name}\ndata: {event_data}\n\n"

    return StreamingResponse(
        sse_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
