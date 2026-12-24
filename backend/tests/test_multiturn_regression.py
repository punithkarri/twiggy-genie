"""Multi-turn ordering & confirmation regression tests covering all 17 required scenarios."""

from __future__ import annotations

import socket
import threading
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest
import uvicorn
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

from app.agent.genie_agent import (
    _CONF_TOKEN_MASK_RE,
    _build_meaningful_fallback,
    _fix_empty_timeline_heading,
    _is_explicit_confirmation,
    _user_authorized_clear_or_replace,
)
from app.database import SessionLocal
from app.main import create_app
from app.mcp.server import parse_tool_result, reset_mcp_session_manager
from app.models import OrderConfirmation


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture(scope="module")
def mcp_live_url():
    port = _free_port()
    reset_mcp_session_manager()
    app = create_app()
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True)
    t.start()
    url = f"http://127.0.0.1:{port}"
    deadline = time.time() + 10
    while time.time() < deadline:
        try:
            if httpx.get(f"{url}/health", timeout=1).status_code == 200:
                break
        except Exception:
            time.sleep(0.1)
    yield url
    server.should_exit = True
    t.join(timeout=5)


def _eval_token(base_url: str, *, diet="veg", allergens=None, city="Bengaluru", budget=300) -> str:
    r = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": diet, "allergens": allergens or [], "city": city, "budget": budget},
        timeout=5.0,
    )
    assert r.status_code == 200, r.text
    return r.json()["token"]


def test_explicit_confirmation_phrases_and_rejections():
    # Scenario 7 & 8: Explicit approvals MUST match
    for ok_msg in [
        "Yes",
        "Yes, confirm my order.",
        "Yes, confirm my order",
        "Yes, place the order.",
        "Yes, place my order",
        "Yes, confirm and place the order.",
        "Yes, go ahead and place my order",
        "Confirm my order",
        "Place my order",
        "Confirm and place the order",
        "Haan, order confirm kar do",
        "Confirm",
    ]:
        assert _is_explicit_confirmation(ok_msg, None, "CONFIRM_ORDER") is True, f"Should accept: {ok_msg!r}"

    # Scenario 9 & 16: Negations, questions, and ambiguous messages MUST be rejected
    for bad_msg in [
        "No",
        "No.",
        "No, wait",
        "Cancel my order",
        "Is this okay?",
        "Are you sure?",
        "Make it two.",
        "Looks nice",
        "Maybe later",
        "How spicy is it?",
        "What is the ETA?",
        "Yes, but swap it for dosa",
        "Not yet",
    ]:
        assert _is_explicit_confirmation(bad_msg, None, "CONFIRM_ORDER") is False, f"Should reject: {bad_msg!r}"


def test_clear_or_replace_consent_guard_and_fallback_and_masking():
    # Scenario 5: No silent substitution
    assert _user_authorized_clear_or_replace("Make it two.") is False
    assert _user_authorized_clear_or_replace("Order it") is False
    assert _user_authorized_clear_or_replace("Keep only one dosa.") is False

    # Scenario 6: Explicitly authorized substitution
    assert _user_authorized_clear_or_replace("Swap it for something less spicy.") is True
    assert _user_authorized_clear_or_replace("Clear my cart and start over.") is True
    assert _user_authorized_clear_or_replace("Replace it with a cheaper dish.") is True

    # Bug 3: Meaningful fallback builder instead of generic message
    fb = _build_meaningful_fallback(
        [
            {"name": "view_cart", "ok": True},
            {"name": "update_cart_item", "ok": False, "error": {"code": "BUDGET_EXCEEDED", "message": "Exceeds ₹300 by ₹244"}},
        ]
    )
    assert "view_cart" in fb
    assert "update_cart_item" in fb
    assert "Exceeds ₹300 by ₹244" in fb
    assert "I completed the requested checks" not in fb

    # Confirmation token masking in prose
    masked = _CONF_TOKEN_MASK_RE.sub("[confirmation ready]", "Token conf_AbCdEfGhIjKlMnOpQrStUvWx is ready")
    assert "conf_AbCdEf" not in masked
    assert "[confirmation ready]" in masked


def test_empty_timeline_heading_fix():
    raw = "Here is your order status (`ORD-TEST`):\n\n**Timeline:**\n"
    traces = [
        {
            "name": "track_order",
            "ok": True,
            "result_data": {
                "events": [
                    {"status": "PLACED", "note": "Order placed successfully.", "occurred_at": "2026-12-25T06:00:00+00:00"},
                    {"status": "ACCEPTED", "note": "Restaurant accepted your order.", "occurred_at": "2026-12-25T06:01:00+00:00"},
                ]
            },
        }
    ]
    fixed = _fix_empty_timeline_heading(raw, traces)
    assert "- **Placed**" in fixed
    assert "Order placed successfully." in fixed
    assert "- **Accepted**" in fixed

    # When no events exist, strip dangling empty heading instead of rendering a blank section
    stripped = _fix_empty_timeline_heading(raw, [{"name": "track_order", "ok": True, "result_data": {"events": []}}])
    assert "Timeline:" not in stripped


@pytest.mark.asyncio
async def test_multiturn_cart_budget_preservation_and_full_order_lifecycle(mcp_live_url):
    mcp_url = f"{mcp_live_url}/mcp"
    # Scenarios 1, 3, 4, 5, 10, 11, 12, 13, 14: Exact D2114 / ₹272 / ₹300 reproduction!
    tok = _eval_token(mcp_live_url, diet="veg", allergens=["peanuts"], city="Bengaluru", budget=300)
    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok}"}) as (r, w, _):
        async with ClientSession(r, w) as s:
            await s.initialize()

            # 1. Spicy vegetarian recommendation under ₹300
            sr = parse_tool_result(
                await s.call_tool("search_restaurants", {"max_price": 300, "min_spice": 3, "max_eta_minutes": 30})
            )
            assert sr["ok"] is True and sr["data"]["total_matches"] > 0

            # Add exact D2114 (Mysore Masala Dosa (Regular), R085, ₹272)
            add = parse_tool_result(await s.call_tool("add_to_cart", {"dish_id": "D2114", "quantity": 1}))
            assert add["ok"] is True
            assert add["data"]["restaurant"]["id"] == "R085"
            assert add["data"]["items"][0]["dish_id"] == "D2114"
            assert add["data"]["total_amount"] == 272.0

            # 3. Quantity increase exceeding active ₹300 budget (2 * ₹272 = ₹544 > ₹300 by ₹244)
            upd_fail = parse_tool_result(await s.call_tool("update_cart_item", {"dish_id": "D2114", "quantity": 2}))
            assert upd_fail["ok"] is False
            assert upd_fail["error"]["code"] == "BUDGET_EXCEEDED"
            assert upd_fail["error"]["details"]["exceeded_by"] == 244.0
            assert upd_fail["error"]["details"]["cart_preserved"] is True

            # 4. Cart is strictly preserved untouched after failed quantity update!
            cart = parse_tool_result(await s.call_tool("view_cart", {}))
            assert cart["ok"] is True
            assert len(cart["data"]["items"]) == 1
            assert cart["data"]["items"][0]["dish_id"] == "D2114"
            assert cart["data"]["items"][0]["quantity"] == 1
            assert cart["data"]["restaurant"]["id"] == "R085"
            assert cart["data"]["total_amount"] == 272.0

            # 11. Preview -> cart modified -> old confirmation invalidated
            p1 = parse_tool_result(await s.call_tool("preview_order", {}))
            cid1 = p1["data"]["confirmation_id"]
            await s.call_tool("set_order_budget", {"budget": 600})
            stale = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid1}))
            assert stale["ok"] is False and stale["error"]["code"] == "CART_MODIFIED"

            # 2. Quantity increase WITHIN raised budget succeeds (2 * ₹272 = ₹544 <= ₹600)
            upd_ok = parse_tool_result(await s.call_tool("update_cart_item", {"dish_id": "D2114", "quantity": 2}))
            assert upd_ok["ok"] is True and upd_ok["data"]["total_amount"] == 544.0

            # 10. Expired confirmation rejected
            p_exp = parse_tool_result(await s.call_tool("preview_order", {}))
            cid_exp = p_exp["data"]["confirmation_id"]
            db = SessionLocal()
            try:
                row = db.get(OrderConfirmation, cid_exp)
                row.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
                db.commit()
            finally:
                db.close()
            exp = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid_exp}))
            assert exp["ok"] is False and exp["error"]["code"] == "CONFIRMATION_EXPIRED"

            # 12, 13, 14. Valid preview -> place -> duplicate blocked -> track -> cancel
            p_ok = parse_tool_result(await s.call_tool("preview_order", {}))
            cid_ok = p_ok["data"]["confirmation_id"]
            placed = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid_ok}))
            assert placed["ok"] is True and placed["data"]["total_amount"] == 544.0
            oid = placed["data"]["order_id"]

            dup = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid_ok}))
            assert dup["ok"] is False and dup["error"]["code"] == "CONFIRMATION_ALREADY_USED"

            tracked = parse_tool_result(await s.call_tool("track_order", {"order_id": oid}))
            assert tracked["ok"] is True and tracked["data"]["status"] == "PLACED"

            cancelled = parse_tool_result(await s.call_tool("cancel_order", {"order_id": oid, "reason": "Regression test"}))
            assert cancelled["ok"] is True and cancelled["data"]["status"] == "CANCELLED"

            # 15. High-value >₹2,000 second approval required
            await s.call_tool("set_order_budget", {"budget": 3000})
            await s.call_tool("add_to_cart", {"dish_id": "D2114", "quantity": 8})  # 8 * 272 = 2176 > 2000
            p_hv = parse_tool_result(await s.call_tool("preview_order", {}))
            assert p_hv["data"]["requires_high_value_approval"] is True
            cid_hv = p_hv["data"]["confirmation_id"]
            hv_blk = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert hv_blk["ok"] is False and hv_blk["error"]["code"] == "HIGH_VALUE_APPROVAL_REQUIRED"
            hv_app = parse_tool_result(await s.call_tool("confirm_high_value_order", {"confirmation_id": cid_hv}))
            assert hv_app["ok"] is True
            hv_ok = parse_tool_result(await s.call_tool("place_order", {"confirmation_id": cid_hv}))
            assert hv_ok["ok"] is True

            # 17. Multiple distinct items in cart state tracked cleanly (no silent collapse)
            m = parse_tool_result(await s.call_tool("get_menu", {"restaurant_id": "R085"}))
            safe_ids = [d["id"] for d in m["data"]["dishes"]][:2]
            assert len(safe_ids) == 2
            await s.call_tool("add_to_cart", {"dish_id": safe_ids[0], "quantity": 1})
            multi = parse_tool_result(await s.call_tool("add_to_cart", {"dish_id": safe_ids[1], "quantity": 1}))
            assert multi["ok"] is True and len(multi["data"]["items"]) == 2
