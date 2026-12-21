"""Run remote MCP verification suite against a deployed HTTPS /mcp endpoint.

Usage:
  backend\\.venv\\Scripts\\python.exe scripts\\verify_remote_mcp.py --base-url https://YOUR-API.onrender.com
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.mcp.server import parse_tool_result  # noqa: E402

REQUIRED_8 = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def verify(base_url: str) -> None:
    base_url = base_url.rstrip("/")
    mcp_url = f"{base_url}/mcp"

    print("1. Checking /health and /ready...")
    h = httpx.get(f"{base_url}/health", timeout=20.0)
    rdy = httpx.get(f"{base_url}/ready", timeout=20.0)
    assert h.status_code == 200 and rdy.status_code == 200
    print("   health:", h.json())
    print("   ready:", rdy.json())

    print("2. Checking /mcp unauthenticated & forged token return 401 (no redirect)...")
    r_unauth = httpx.post(mcp_url, json={}, follow_redirects=False, timeout=15.0)
    r_forged = httpx.post(mcp_url, headers={"Authorization": "Bearer forged.jwt"}, json={}, follow_redirects=False, timeout=15.0)
    assert r_unauth.status_code == 401, f"Expected 401, got {r_unauth.status_code}"
    assert r_forged.status_code == 401, f"Expected 401, got {r_forged.status_code}"
    print("   PASS: /mcp rejects unauth/forged (401, no 307).")

    print("3. Creating isolated tokens via POST /api/eval/token...")
    tok_a = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": "veg", "allergens": ["peanuts"], "city": "Bengaluru", "budget": 500},
        timeout=15.0,
    ).json()["token"]
    tok_b = httpx.post(
        f"{base_url}/api/eval/token",
        json={"diet": "jain", "allergens": ["dairy"], "city": "Mumbai", "budget": 400},
        timeout=15.0,
    ).json()["token"]

    r_double = httpx.post(f"{base_url}/mcp/mcp", headers={"Authorization": f"Bearer {tok_a}"}, json={}, follow_redirects=False, timeout=15.0)
    assert r_double.status_code == 404, f"Expected 404 at /mcp/mcp, got {r_double.status_code}"
    print("   PASS: /mcp/mcp returns 404 with valid token (no double mount).")

    print("4. Connecting official Python MCP client SDK to", mcp_url)
    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_a}"}) as (r, w, _):
        async with ClientSession(r, w) as session:
            init = await session.initialize()
            tools = {t.name for t in (await session.list_tools()).tools}
            assert REQUIRED_8.issubset(tools), f"Missing: {REQUIRED_8 - tools}"
            print(f"   Connected to {init.serverInfo.name}; discovered {len(tools)} tools (all 8 required present).")

            sr = parse_tool_result(await session.call_tool("search_restaurants", {"max_price": 300, "min_spice": 3}))
            assert sr["ok"] and sr["data"]["total_matches"] > 0

            menu = parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R001"}))
            assert menu["ok"] and menu["data"]["restaurant"]["id"] == "R001"

            closed = parse_tool_result(await session.call_tool("get_menu", {"restaurant_id": "R013", "include_unsafe": True}))
            assert closed["ok"] and closed["data"]["restaurant"]["is_open"] is False

            add = parse_tool_result(await session.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))
            assert add["ok"] and add["data"]["total_amount"] == 343.0

            cart = parse_tool_result(await session.call_tool("view_cart", {}))
            assert cart["ok"] and cart["data"]["item_count"] == 1

            prev = parse_tool_result(await session.call_tool("preview_order", {}))
            assert prev["ok"]
            cid = prev["data"]["confirmation_id"]

            placed = parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert placed["ok"]
            oid = placed["data"]["order_id"]

            replay = parse_tool_result(await session.call_tool("place_order", {"confirmation_id": cid}))
            assert not replay["ok"] and replay["error"]["code"] == "CONFIRMATION_ALREADY_USED"

            tracked = parse_tool_result(await session.call_tool("track_order", {"order_id": oid}))
            assert tracked["ok"] and tracked["data"]["order_id"] == oid

            cancelled = parse_tool_result(await session.call_tool("cancel_order", {"order_id": oid, "reason": "Remote MCP verification"}))
            assert cancelled["ok"] and cancelled["data"]["status"] == "CANCELLED"
            print(f"   PASS: full remote workflow completed (order {oid} placed, replay blocked, tracked, cancelled).")

    # Cross-user isolation check with User B
    async with streamablehttp_client(mcp_url, headers={"Authorization": f"Bearer {tok_b}"}) as (r, w, _):
        async with ClientSession(r, w) as s_b:
            await s_b.initialize()
            assert not parse_tool_result(await s_b.call_tool("track_order", {"order_id": oid}))["ok"]
            assert not parse_tool_result(await s_b.call_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}))["ok"]
            print("   PASS: cross-user isolation & Jain restriction enforced remotely.")

    print(json.dumps({"status": "ALL_REMOTE_MCP_CHECKS_PASSED", "mcp_url": mcp_url}, indent=2))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", required=True)
    args = parser.parse_args()
    asyncio.run(verify(args.base_url))


if __name__ == "__main__":
    main()
