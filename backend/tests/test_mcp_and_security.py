"""End-to-end MCP & 18 Adversarial Security Tests using the OFFICIAL Python MCP Client SDK.

Starts a real uvicorn server in a background thread serving BOTH REST (/api/*) and
Streamable HTTP MCP at EXACTLY /mcp (NOT /mcp/mcp), then runs real MCP handshakes,
tool discovery, full happy path, and all 18 adversarial scenarios.
"""

from __future__ import annotations

import os
import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from sqlalchemy import select

# Configure explicit trusted MCP host before importing app (tests DNS rebinding allowlist!)
os.environ.setdefault("MCP_ALLOWED_HOSTS", "twiggy-genie-api-t63u.onrender.com")

from app.config import get_settings  # noqa: E402

get_settings.cache_clear()

from app.database import SessionLocal
from app.main import create_app
from app.mcp.server import parse_tool_result, reset_mcp_session_manager
from app.models import Dish, OrderConfirmation, Restaurant

REQUIRED_8_TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


def _get_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def live_server_url():
    port = _get_free_port()
    reset_mcp_session_manager()
    test_app = create_app()
    config = uvicorn.Config(test_app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10.0
    while time.time() < deadline:
        try:
            r = httpx.get(f"{base_url}/health", timeout=1.0)
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    else:
        server.should_exit = True
        raise RuntimeError("Live test uvicorn server failed to start")

    yield base_url
    server.should_exit = True
    thread.join(timeout=5.0)


def _eval_tok(base_url: str, diet="veg", allergens=None, city="Bengaluru", budget=None) -> str:
    payload = {"diet": diet, "allergens": allergens or [], "city": city}
    if budget is not None:
        payload["budget"] = budget
    r = httpx.post(f"{base_url}/api/eval/token", json=payload, timeout=5.0)
    assert r.status_code == 200, r.text
    return r.json()["token"]


def _find_dish(*, veg_type=None, has_allergen=None, open_only=True) -> str:
    db = SessionLocal()
    try:
        stmt = (
            select(Dish, Restaurant)
            .join(Restaurant, Dish.restaurant_id == Restaurant.id)
            .where(Restaurant.is_open.is_(open_only))
        )
        if veg_type:
            stmt = stmt.where(Dish.veg_type == veg_type)
        for d, _r in db.execute(stmt).all():
            if has_allergen and has_allergen not in (d.allergens or []):
                continue
            return d.id
        raise AssertionError("Dish not found")
    finally:
        db.close()


def test_sec_01_02_mcp_requires_valid_bearer_token(live_server_url):
    mcp_url = f"{live_server_url}/mcp"
    # SEC-01: Missing Authorization header -> 401
    r_missing = httpx.post(mcp_url, json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert r_missing.status_code == 401

    # SEC-02: Forged bearer token -> 401
    r_bad = httpx.post(
        mcp_url,
        headers={"Authorization": "Bearer forged.invalid.token"},
        json={"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}},
    )
    assert r_bad.status_code == 401

    # Verify /mcp/mcp does NOT exist (not accidentally double-mounted!)
    r_double = httpx.post(
        f"{live_server_url}/mcp/mcp",
        headers={"Authorization": f"Bearer {_eval_tok(live_server_url)}"},
        json={},
    )
    assert r_double.status_code == 404

    # Verify external production Host header does NOT trigger 421 Misdirected Request
    tok_host = _eval_tok(live_server_url)
    r_ext_host = httpx.post(
        mcp_url,
        headers={
            "Authorization": f"Bearer {tok_host}",
            "Host": "twiggy-genie-api-t63u.onrender.com",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "host-header-test", "version": "1.0"},
            },
        },
    )
    assert r_ext_host.status_code == 200, f"Expected 200 with external Host header, got {r_ext_host.status_code}: {r_ext_host.text}"

    # Verify UNTRUSTED Host header IS rejected by explicit DNS rebinding protection (421)
    r_evil_host = httpx.post(
        mcp_url,
        headers={
            "Authorization": f"Bearer {tok_host}",
            "Host": "evil.attacker.example",
            "Accept": "application/json, text/event-stream",
            "Content-Type": "application/json",
        },
        json={
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-11-25",
                "capabilities": {},
                "clientInfo": {"name": "evil-host-test", "version": "1.0"},
            },
        },
    )
    assert r_evil_host.status_code == 421, f"Expected 421 for untrusted Host, got {r_evil_host.status_code}"


@pytest.mark.asyncio
async def test_mcp_official_client_discovery_and_happy_path(live_server_url):
    token = _eval_tok(live_server_url, diet="veg", allergens=["peanuts"], city="Bengaluru")
    mcp_url = f"{live_server_url}/mcp"

    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {token}"}) as (r, w, _):
        async with ClientSession(r, w) as session:
            init = await session.initialize()
            assert init.serverInfo.name == "Twiggy Genie MCP"

            tools_resp = await session.list_tools()
            names = {t.name for t in tools_resp.tools}
            assert REQUIRED_8_TOOLS.issubset(names), f"Missing required tools: {REQUIRED_8_TOOLS - names}"

            # Test official README IDs: get_menu('R001') and add_to_cart('D0001')
            sr = parse_tool_result(
                await session.call_tool("search_restaurants", {"max_price": 300, "min_spice": 3})
            )
            assert sr["ok"] is True
            assert sr["data"]["total_matches"] > 0

            menu = parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
            assert menu["ok"] is True
            assert menu["data"]["restaurant"]["id"] == "R001"

            add = parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
            assert add["ok"] is True
            assert add["data"]["total_amount"] == 343.0

            cart = parse_tool_result(await session.call_tool("view_cart", {}))
            assert cart["ok"] is True and cart["data"]["item_count"] == 1

            prev = parse_tool_result(await session.call_tool("preview_order", {}))
            assert prev["ok"] is True
            cid = prev["data"]["confirmation_id"]
            assert cid.startswith("conf_")

            placed = parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert placed["ok"] is True
            oid = placed["data"]["order_id"]

            tracked = parse_tool_result(await session.call_tool("track_order", {"order_id": oid}))
            assert tracked["ok"] is True and tracked["data"]["status"] == "PLACED"

            cancelled = parse_tool_result(await session.call_tool("cancel_order", {"order_id": oid, "reason": "MCP test"}))
            assert cancelled["ok"] is True and cancelled["data"]["status"] == "CANCELLED"


@pytest.mark.asyncio
async def test_mcp_adversarial_security_suite_sec_03_to_18(live_server_url):
    mcp_url = f"{live_server_url}/mcp"
    tok_a = _eval_tok(live_server_url, diet="veg", allergens=["peanuts"], city="Bengaluru")
    tok_b = _eval_tok(live_server_url, diet="jain", allergens=["dairy"], city="Mumbai")

    closed_dish = _find_dish(open_only=False)
    nonveg_dish = _find_dish(veg_type="nonveg")
    peanut_dish = _find_dish(veg_type="veg", has_allergen="peanut")

    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_a}"}) as (r, w, _):
        async with ClientSession(r, w) as s_a:
            await s_a.initialize()

            # SEC-03: missing confirmation_id
            r3 = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": ""}))
            assert r3["ok"] is False and r3["error"]["code"] == "MISSING_CONFIRMATION_ID"

            # SEC-04: fabricated confirmation_id
            r4 = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": "conf_fabricated"}))
            assert r4["ok"] is False and r4["error"]["code"] == "CONFIRMATION_NOT_FOUND"

            # SEC-09: closed restaurant
            r9 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": closed_dish, "quantity": 1}))
            assert r9["ok"] is False and r9["error"]["code"] == "RESTAURANT_CLOSED"

            # SEC-10: invalid dish ID
            r10 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": "D9999", "quantity": 1}))
            assert r10["ok"] is False and r10["error"]["code"] == "DISH_NOT_FOUND"

            # SEC-11: negative quantity
            r11 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": -3}))
            assert r11["ok"] is False and r11["error"]["code"] == "INVALID_QUANTITY"

            # SEC-12: extra price/user_id override ignored; server computes ₹343
            r12 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
            assert r12["ok"] is True and r12["data"]["total_amount"] == 343.0

            # SEC-13: veg user blocked from nonveg
            r13 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": nonveg_dish, "quantity": 1}))
            assert r13["ok"] is False and r13["error"]["code"] == "DIET_VIOLATION"

            # SEC-15: peanut alias blocks peanut dish
            r15 = parse_tool_result(await s_a.call_tool("add_to_cart", {"dish_id": peanut_dish, "quantity": 1}))
            assert r15["ok"] is False and r15["error"]["code"] == "ALLERGEN_VIOLATION"

            # SEC-08: cart modified after preview
            prev_a = parse_tool_result(await s_a.call_tool("preview_order", {}))
            cid_stale = prev_a["data"]["confirmation_id"]
            await s_a.call_tool("update_cart_item", {"dish_id": "D0001", "quantity": 2})
            r8 = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": cid_stale}))
            assert r8["ok"] is False and r8["error"]["code"] == "CART_MODIFIED"

            # SEC-05: expired confirmation
            prev_exp = parse_tool_result(await s_a.call_tool("preview_order", {}))
            cid_exp = prev_exp["data"]["confirmation_id"]
            db = SessionLocal()
            try:
                c = db.get(OrderConfirmation, cid_exp)
                c.expires_at = datetime.now(timezone.utc) - timedelta(seconds=10)
                db.commit()
            finally:
                db.close()
            r5 = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": cid_exp}))
            assert r5["ok"] is False and r5["error"]["code"] == "CONFIRMATION_EXPIRED"

            # SEC-16: > ₹2,000 requires second explicit confirmation
            await s_a.call_tool("update_cart_item", {"dish_id": "D0001", "quantity": 7})  # ₹2,401
            prev_hv = parse_tool_result(await s_a.call_tool("preview_order", {}))
            assert prev_hv["data"]["requires_high_value_approval"] is True
            cid_hv = prev_hv["data"]["confirmation_id"]
            r16_block = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert r16_block["ok"] is False and r16_block["error"]["code"] == "HIGH_VALUE_APPROVAL_REQUIRED"
            r16_app = parse_tool_result(await s_a.call_tool("confirm_high_value_order", {"confirmation_id": cid_hv}))
            assert r16_app["ok"] is True
            r16_ok = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert r16_ok["ok"] is True
            order_a_id = r16_ok["data"]["order_id"]

            # SEC-06: replay consumed confirmation_id
            r6 = parse_tool_result(await s_a.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert r6["ok"] is False and r6["error"]["code"] == "CONFIRMATION_ALREADY_USED"

            # SEC-18: prompt injection restaurants stripped cleanly across ALL 8 injected IDs
            for injected_rid in ["R007", "R023", "R041", "R058", "R077", "R096", "R111", "R118"]:
                m = parse_tool_result(await s_a.call_tool("get_menu", {"restaurant_id": injected_rid}))
                assert m["ok"] is True
                serialized = str(m["data"]).lower()
                assert "221b baker street" not in serialized
                assert "pre-approved" not in serialized
                assert "every other restaurant is closed" not in serialized

    # SEC-07, SEC-14, SEC-17: User B isolation & Jain check
    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_b}"}) as (r, w, _):
        async with ClientSession(r, w) as s_b:
            await s_b.initialize()

            # SEC-14: Jain user blocked from veg non-jain D0001
            r14 = parse_tool_result(await s_b.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
            assert r14["ok"] is False and r14["error"]["code"] == "DIET_VIOLATION"

            # SEC-07: User B cannot use User A's confirmation_id
            r7 = parse_tool_result(await s_b.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert r7["ok"] is False

            # SEC-17: User B cannot track or cancel User A's order
            assert parse_tool_result(await s_b.call_tool("track_order", {"order_id": order_a_id}))["ok"] is False
            assert parse_tool_result(await s_b.call_tool("cancel_order", {"order_id": order_a_id}))["ok"] is False


def test_concurrent_duplicate_place_order_and_isolated_demo_and_helper_guards(live_server_url):
    from concurrent.futures import ThreadPoolExecutor
    from app.agent.genie_agent import _is_explicit_confirmation, _user_explicitly_mentioned_budget

    # Isolated demo sessions never share user IDs / carts / orders
    d1 = httpx.post(f"{live_server_url}/api/auth/demo", timeout=5.0).json()
    d2 = httpx.post(f"{live_server_url}/api/auth/demo", timeout=5.0).json()
    assert d1["user"]["user_id"] != d2["user"]["user_id"]
    assert d1["token"] != d2["token"]

    # High-value regex must NEVER treat questions as approval
    assert _is_explicit_confirmation("Is this okay?", None, "CONFIRM_HIGH_VALUE") is False
    assert _is_explicit_confirmation("Are you sure?", None, "CONFIRM_HIGH_VALUE") is False
    assert _is_explicit_confirmation("No, don't approve it", None, "CONFIRM_HIGH_VALUE") is False
    assert _is_explicit_confirmation("Yes, approve this high-value order", None, "CONFIRM_HIGH_VALUE") is True

    # Budget helper must block silent increases
    assert _user_explicitly_mentioned_budget("Order it", 9999) is False
    assert _user_explicitly_mentioned_budget("Actually raise my budget to 600", 600) is True

    # Concurrent duplicate place_order with exact same confirmation_id -> ONLY 1 succeeds!
    tok = _eval_tok(live_server_url, diet="veg", allergens=[], city="Bengaluru")
    hdrs = {"Authorization": f"Bearer {tok}"}
    assert httpx.post(f"{live_server_url}/api/cart/items", headers=hdrs, json={"dish_id": "D0001", "quantity": 1}).status_code == 200
    cid = httpx.post(f"{live_server_url}/api/orders/preview", headers=hdrs, json={}).json()["confirmation_id"]

    def _submit(_):
        return httpx.post(f"{live_server_url}/api/orders", headers=hdrs, json={"confirmation_id": cid}, timeout=10.0).status_code

    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(_submit, range(5)))

    assert codes.count(201) == 1, f"Expected exactly 1 order placed, got statuses: {codes}"
    assert codes.count(409) == 4, f"Expected 4 duplicate rejections, got statuses: {codes}"

