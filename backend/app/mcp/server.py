"""Official Python MCP Server (FastMCP) exposing Twiggy Commerce over Streamable HTTP at /mcp.

Security model:
- ASGI Bearer-token middleware validates Authorization: Bearer <token> on EVERY /mcp request
  BEFORE FastMCP dispatches any tool call.
- Authenticated user_id is passed via a request-scoped ContextVar (never trusted from tool args).
- Reuses the exact same SQLAlchemy models and service layer as the Commerce REST API.
"""

from __future__ import annotations

import contextvars
import json
from decimal import Decimal
from typing import Any, Literal

from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from app.auth.dependencies import resolve_user_from_token
from app.config import get_settings
from app.database import SessionLocal
from app.guardrails.errors import DomainError
from app.models import User
from app.services import cart_service, catalog_service, order_service
from app.services.auth_service import get_profile

_current_user_id: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "twiggy_mcp_user_id", default=None
)

# Mount FastMCP at /mcp with streamable_http_path="/" so the final endpoint is EXACTLY /mcp
# (NOT /mcp/mcp!). Enforce explicit trusted Host allowlist for DNS rebinding protection.
_mcp_trusted_hosts = get_settings().mcp_trusted_hosts
mcp = FastMCP(
    name="Twiggy Genie MCP",
    instructions=(
        "Twiggy Genie food-ordering MCP server. All tools execute for the authenticated "
        "bearer-token user. Dietary, allergen, budget, closed-restaurant, and confirmation "
        "rules are enforced server-side. Always call preview_order and obtain explicit user "
        "confirmation before calling place_order. For orders above ₹2,000, obtain a second "
        "explicit approval and call confirm_high_value_order first."
    ),
    stateless_http=True,
    json_response=True,
    streamable_http_path="/",
    transport_security=TransportSecuritySettings(
        enable_dns_rebinding_protection=True,
        allowed_hosts=_mcp_trusted_hosts,
    ),
)


def _ok(data: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "data": data, "error": None}


def _err(code: str, message: str, details: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"ok": False, "data": None, "error": {"code": code, "message": message, "details": details or {}}}


def _get_authed_context():
    user_id = _current_user_id.get()
    if not user_id:
        raise DomainError("UNAUTHORIZED", "Missing authenticated user context.", status_code=401)
    db = SessionLocal()
    user = db.get(User, user_id)
    if not user or not user.is_active:
        db.close()
        raise DomainError("UNAUTHORIZED", "Authenticated user not found or inactive.", status_code=401)
    profile = get_profile(db, user)
    return db, user, profile


# ---------------------------------------------------------------------------
# REQUIRED 8 MCP TOOLS (exact names required by evaluation contract)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="search_restaurants",
    description=(
        "Search open restaurants and safe matching dishes. Automatically enforces the "
        "authenticated user's stored diet and allergen restrictions. Returns sanitized "
        "structured data (untrusted restaurant descriptions are excluded). "
        "IMPORTANT: Leave `query` empty unless searching a specific dish/restaurant name "
        "(like 'biryani', 'paneer', 'prawn', 'dosa'); use structured filters for diet, "
        "spice_level (0=mild/dessert to 5=very spicy), max_price, cuisine, and max_eta_minutes."
    ),
)
def search_restaurants(
    query: str | None = None,
    city: str | None = None,
    cuisine: str | None = None,
    diet: Literal["veg", "jain", "eggetarian", "nonveg"] | None = None,
    exclude_allergens: list[str] | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    open_only: bool = True,
    limit: int = 10,
) -> dict[str, Any]:
    db = None
    try:
        db, _user, profile = _get_authed_context()
        data = catalog_service.search_restaurants(
            db,
            profile,
            query=query,
            city=city,
            cuisine=cuisine,
            diet=diet,
            exclude_allergens=exclude_allergens,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            min_rating=min_rating,
            max_eta_minutes=max_eta_minutes,
            open_only=open_only,
            limit=limit,
            include_untrusted_description=False,
        )
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="get_menu",
    description=(
        "Retrieve a restaurant's menu (e.g., restaurant_id='R001') with diet, allergen, "
        "spice_level (0-5), price (INR), prep_minutes, and estimated ETA. Unsafe dishes "
        "are excluded by default; set include_unsafe=true only to explain why a specific "
        "dish is blocked."
    ),
)
def get_menu(
    restaurant_id: str,
    query: str | None = None,
    max_price: float | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    include_unsafe: bool = False,
) -> dict[str, Any]:
    db = None
    try:
        db, _user, profile = _get_authed_context()
        data = catalog_service.get_menu(
            db,
            profile,
            restaurant_id=restaurant_id,
            query=query,
            max_price=max_price,
            min_spice=min_spice,
            max_spice=max_spice,
            include_unsafe=include_unsafe,
        )
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="add_to_cart",
    description=(
        "Add a dish (e.g., dish_id='D0001') to the authenticated user's cart. "
        "Strictly enforces open restaurant, dish availability, positive integer quantity, "
        "diet, allergen restrictions, server-side pricing, and single-restaurant cart rule."
    ),
)
def add_to_cart(
    dish_id: str,
    quantity: int = 1,
    replace_cart: bool = False,
) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = cart_service.add_to_cart(
            db,
            user,
            profile,
            dish_id=dish_id,
            quantity=quantity,
            replace_cart=replace_cart,
        )
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="view_cart",
    description="View the authenticated user's current cart, server-calculated total, active budget, and confirmation status.",
)
def view_cart() -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        cart = cart_service.get_or_create_cart(db, user)
        data = cart_service.serialize_cart(db, cart, profile)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="preview_order",
    description=(
        "Validate the cart (diet, allergens, restaurant open status, active budget), "
        "compute final server-side payable total, and issue a single-use, expiring "
        "confirmation_id bound to the exact cart version and fingerprint. "
        "Always call this BEFORE place_order."
    ),
)
def preview_order(active_budget: float | None = None) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        budget_dec = Decimal(str(active_budget)) if active_budget is not None else None
        data = order_service.preview_order(
            db,
            user,
            profile,
            active_budget=budget_dec,
        )
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="place_order",
    description=(
        "Atomically consume a valid, unexpired confirmation_id returned by preview_order "
        "and place the order. Rejects missing, invalid, expired, reused, cross-user, or "
        "stale-cart confirmations. Orders strictly above ₹2,000 require confirm_high_value_order first."
    ),
)
def place_order(confirmation_id: str) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = order_service.place_order(
            db,
            user,
            profile,
            confirmation_id=confirmation_id,
        )
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="track_order",
    description="Track live simulated status and event timeline for an order belonging to the authenticated user.",
)
def track_order(order_id: str) -> dict[str, Any]:
    db = None
    try:
        db, user, _profile = _get_authed_context()
        data = order_service.track_order(db, user, order_id=order_id)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="cancel_order",
    description="Cancel an order owned by the authenticated user if it is still in PLACED or ACCEPTED state.",
)
def cancel_order(order_id: str, reason: str | None = None) -> dict[str, Any]:
    db = None
    try:
        db, user, _profile = _get_authed_context()
        data = order_service.cancel_order(db, user, order_id=order_id, reason=reason)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


# ---------------------------------------------------------------------------
# ADDITIVE HELPER TOOLS (do NOT replace or rename the 8 required tools above)
# ---------------------------------------------------------------------------


@mcp.tool(
    name="update_cart_item",
    description="Update the quantity of a dish already in the cart (0 removes it). Invalidates any previous confirmation.",
)
def update_cart_item(dish_id: str, quantity: int) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = cart_service.update_cart_item(db, user, profile, dish_id=dish_id, quantity=quantity)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="remove_from_cart",
    description="Remove a dish from the authenticated user's cart.",
)
def remove_from_cart(dish_id: str) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = cart_service.remove_from_cart(db, user, profile, dish_id=dish_id)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="clear_cart",
    description="Remove all items from the authenticated user's cart.",
)
def clear_cart() -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = cart_service.clear_cart(db, user, profile)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="set_order_budget",
    description="Set an explicit request-specific budget (INR) for the current cart/order.",
)
def set_order_budget(budget: float) -> dict[str, Any]:
    db = None
    try:
        db, user, profile = _get_authed_context()
        data = cart_service.set_active_budget(db, user, profile, budget=Decimal(str(budget)))
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


@mcp.tool(
    name="confirm_high_value_order",
    description=(
        "Record the mandatory SECOND explicit user approval for orders strictly above ₹2,000. "
        "Only call after the user explicitly re-confirms the high-value total shown in preview_order."
    ),
)
def confirm_high_value_order(confirmation_id: str) -> dict[str, Any]:
    db = None
    try:
        db, user, _profile = _get_authed_context()
        data = order_service.confirm_high_value_order(db, user, confirmation_id=confirmation_id)
        return _ok(data)
    except DomainError as exc:
        return _err(exc.code, exc.message, exc.details)
    finally:
        if db is not None:
            db.close()


# ---------------------------------------------------------------------------
# ASGI Bearer Auth Middleware wrapping the mounted FastMCP sub-application
# ---------------------------------------------------------------------------


class MCPBearerAuthMiddleware:
    """Rejects unauthenticated or invalid-token HTTP requests to /mcp with 401."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        # Allow CORS preflight requests to pass cleanly
        if scope.get("method") == "OPTIONS":
            await self.app(scope, receive, send)
            return

        headers = dict(scope.get("headers") or [])
        auth_bytes = headers.get(b"authorization", b"")
        auth_value = auth_bytes.decode("latin1").strip()

        if not auth_value.lower().startswith("bearer "):
            resp = JSONResponse(
                {"error": {"code": "UNAUTHORIZED", "message": "Missing Authorization: Bearer <token> header."}},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        raw_token = auth_value[7:].strip()
        db = SessionLocal()
        try:
            user = resolve_user_from_token(db, raw_token)
            user_id = user.id if user else None
        finally:
            db.close()

        if not user_id:
            resp = JSONResponse(
                {"error": {"code": "INVALID_TOKEN", "message": "Invalid or expired Bearer token."}},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        token_ctx = _current_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            _current_user_id.reset(token_ctx)


def get_mcp_asgi_app() -> ASGIApp:
    """Return the Bearer-authenticated FastMCP Streamable HTTP ASGI application."""
    raw_app = mcp.streamable_http_app()
    return MCPBearerAuthMiddleware(raw_app)


def reset_mcp_session_manager() -> None:
    """Reset FastMCP session manager cleanly for isolated multi-lifespan test runs."""
    if getattr(mcp, "_session_manager", None) is not None:
        mcp._session_manager = None


def parse_tool_result(result: Any) -> dict[str, Any]:
    """Helper to parse CallToolResult from official MCP client into a Python dict."""
    if getattr(result, "structuredContent", None):
        sc = result.structuredContent
        if isinstance(sc, dict) and "ok" in sc:
            return sc
        if isinstance(sc, dict) and "result" in sc and isinstance(sc["result"], dict):
            return sc["result"]
    content = getattr(result, "content", None) or []
    for item in content:
        text = getattr(item, "text", None)
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
            except json.JSONDecodeError:
                return {"ok": not getattr(result, "isError", False), "data": {"text": text}, "error": None}
    return {"ok": not getattr(result, "isError", False), "data": {}, "error": None}
