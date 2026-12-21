# Twiggy Genie — Final Implementation Plan (Phase 0)

## 1. Architecture Summary

A single FastAPI backend hosts three cleanly separated layers sharing one service layer and one PostgreSQL database:

1. **Twiggy Commerce REST API (`/api/...`)** — Auth, profile, restaurant/menu discovery, cart management, previews, orders, cancellation, SSE order tracking, SSE chat endpoint, and `POST /api/eval/token`.
2. **Twiggy MCP Server (`/mcp`)** — Official Python `mcp` SDK (`FastMCP` with `stateless_http=True`), mounted inside FastAPI using Streamable HTTP transport and ASGI Bearer-token authentication middleware. Exposes the exact 8 required typed tools (plus optional cart-management helper tools without renaming any required tool).
3. **Genie Web Agent (`/api/chat/stream`)** — Lightweight Python agent orchestrator using `google-genai` (manual function calling for full control over streaming, guardrails, and deterministic confirmation state). It connects to the **actual `/mcp` endpoint** via the official `mcp` client SDK using the user's bearer token — zero bypass to database or internal services.

```text
React + TypeScript + Vite + Tailwind UI ──SSE/REST──► FastAPI (/api/*)
                                                           │
External MCP Client (Inspector / Claude / etc.)            ├──► Genie Agent (google-genai)
        │                                                  │         │
        └───────────── Streamable HTTP + Bearer ───────────┴──► /mcp (FastMCP)
                                                                     │
                                                             Shared Service &
                                                             Guardrail Layer
                                                                     │
                                                           SQLAlchemy + PostgreSQL
```

### Environment Findings & Compatibility Notes (verified 2026-12-21)

- **Python:** `3.13.7` (`pip 25.2`) — will create an isolated `backend/.venv` in Phase 1.
- **Node / npm:** `v22.20.0` / `npm 10.9.3` (no `pnpm` installed — use `npm`).
- **Git:** `2.56.1.windows.1` (workspace not yet initialized as a git repo).
- **Docker:** `29.8.0` installed (no local `psql` binary on PATH). For Phase 1 development we will support PostgreSQL via **Neon (managed PostgreSQL)** or Docker Postgres via `DATABASE_URL`, with SQLite used strictly if needed only for isolated fast unit tests (never pretending SQLite is Postgres).
- **Key Python libraries:**
  - `fastapi`, `uvicorn`, `pydantic` (v2), `pydantic-settings`
  - `sqlalchemy` (v2), `alembic`, `psycopg[binary]`
  - `mcp` (official Python SDK — `FastMCP.streamable_http_app()` mounted at `/mcp` with `mcp.session_manager.run()` inside FastAPI `lifespan`)
  - `google-genai` (official modern SDK, manual function calling with configurable `GEMINI_MODEL`, default `gemini-2.5-flash`)
  - `pwdlib[argon2]` (Argon2id password hashing) and `pyjwt` (HS256 bearer tokens with `sub`, `iat`, `exp`, `jti`, `token_type`)
  - `pytest`, `pytest-asyncio`, `httpx`

---

## 2. Proposed PostgreSQL Database Schema

All currency columns use `NUMERIC(10, 2)` mapped to Python `Decimal`. Timestamps are timezone-aware UTC (`TIMESTAMPTZ`).

| Table | Purpose | Key Columns & Constraints | Indexes |
| --- | --- | --- | --- |
| `users` | Auth identity | `id` (UUID PK), `email` (unique, nullable for eval users? No — use unique synthetic email `eval-<uuid>@twiggy.local`), `password_hash`, `is_eval` (bool), `is_active` (bool), `created_at` | `email` (unique) |
| `user_profiles` | Ordering preferences | `user_id` (UUID PK/FK → `users.id`), `full_name`, `address`, `city`, `lat` (nullable float), `lng` (nullable float), `diet` (CHECK: `veg`, `jain`, `eggetarian`, `nonveg`), `allergens` (`JSONB` list of canonical singular tokens), `default_budget` (`NUMERIC(10,2)`, nullable, CHECK > 0), `updated_at` | `city` |
| `restaurants` | Seeded catalog | `id` (VARCHAR(10) PK, e.g. `R001`), `name`, `city`, `cuisine`, `description`, `lat`, `lng`, `rating`, `open_hours`, `is_open` (bool), `price_band` (int CHECK 1..4) | `(city, is_open)`, `cuisine`, `rating` |
| `dishes` | Seeded catalog | `id` (VARCHAR(10) PK, e.g. `D0001`), `restaurant_id` (FK → `restaurants.id`), `name`, `veg_type` (CHECK: `veg`, `egg`, `nonveg`), `jain_friendly` (bool), `spice_level` (int CHECK **0..5**), `allergens` (`JSONB` list), `price` (`NUMERIC(10,2)` CHECK > 0), `prep_minutes` (int CHECK > 0), `rating` (float), `is_available` (bool default `true`). **NO unique constraint on `(restaurant_id, name)`** because dataset has 739 duplicate pairs! | `restaurant_id`, `(veg_type, jain_friendly)`, `price`, `spice_level`, `prep_minutes` |
| `carts` | One active cart per user | `id` (UUID PK), `user_id` (UUID UNIQUE FK → `users.id`), `restaurant_id` (nullable FK → `restaurants.id`), `active_budget` (nullable `NUMERIC(10,2)`), `version` (int default 1, incremented on every mutation), `updated_at` | `user_id` (unique) |
| `cart_items` | Cart line items | `id` (UUID PK), `cart_id` (FK → `carts.id` ON DELETE CASCADE), `dish_id` (FK → `dishes.id`), `quantity` (int CHECK `quantity > 0`), `unit_price_snapshot` (`NUMERIC(10,2)` — refreshed from `dishes.price` server-side), `created_at`, `updated_at`; UNIQUE `(cart_id, dish_id)` | `cart_id` |
| `order_confirmations` | Single-use preview tokens | `id` (VARCHAR(64) PK — cryptographically random `conf_<token>`), `user_id` (FK → `users.id`), `cart_id` (FK → `carts.id`), `cart_version` (int), `cart_fingerprint` (SHA-256 hex of sorted `(dish_id, qty, price)` + restaurant + total + delivery_address), `subtotal`, `delivery_fee`, `tax_amount`, `total_amount` (`NUMERIC(10,2)`), `requires_high_value_approval` (bool — `true` iff `total_amount > 2000.00`), `high_value_approved` (bool default `false`), `high_value_approved_at` (nullable timestamptz), `expires_at` (timestamptz — default `TTL = 10 minutes`), `consumed_at` (nullable timestamptz), `order_id` (nullable FK → `orders.id`), `created_at` | `(user_id, consumed_at)`, `expires_at` |
| `orders` | Placed orders | `id` (VARCHAR(32) PK, e.g. `ORD-<hex>`), `user_id` (FK → `users.id`), `restaurant_id` (FK → `restaurants.id`), `confirmation_id` (UNIQUE FK → `order_confirmations.id`), `status` (CHECK: `PLACED`, `ACCEPTED`, `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`, `CANCELLED`), `delivery_address`, `delivery_city`, `estimated_eta_minutes` (int), `subtotal`, `delivery_fee`, `tax_amount`, `total_amount` (`NUMERIC(10,2)`), `placed_at`, `cancelled_at` (nullable), `cancel_reason` (nullable), `updated_at` | `(user_id, placed_at DESC)`, `status` |
| `order_items` | Immutable snapshot | `id` (UUID PK), `order_id` (FK → `orders.id` ON DELETE CASCADE), `dish_id` (FK → `dishes.id`), `dish_name_snapshot`, `unit_price` (`NUMERIC(10,2)`), `quantity` (int CHECK > 0), `line_total` (`NUMERIC(10,2)`) | `order_id` |
| `order_status_events` | Audit & restart-safe timeline | `id` (UUID PK), `order_id` (FK → `orders.id` ON DELETE CASCADE), `status`, `note`, `occurred_at` (timestamptz) | `(order_id, occurred_at)` |
| `conversations` | Multi-turn agent state | `id` (UUID PK), `user_id` (FK → `users.id`), `title`, `active_budget` (nullable `NUMERIC(10,2)`), `pending_confirmation_id` (nullable FK → `order_confirmations.id`), `awaiting_confirmation_stage` (`NONE` / `CONFIRM_ORDER` / `CONFIRM_HIGH_VALUE`), `last_search_context` (`JSONB` — remembers recent dishes for *"make it two"* / *"add the paneer"*), `created_at`, `updated_at` | `(user_id, updated_at DESC)` |
| `conversation_messages` | Chat history + tool trace | `id` (UUID PK), `conversation_id` (FK → `conversations.id` ON DELETE CASCADE), `role` (`user`/`assistant`/`tool`), `content` (text), `tool_calls` (`JSONB` nullable), `created_at` | `(conversation_id, created_at)` |

*(Good-to-have/bonus tables added in Phase 5 only when implementing G2 preference memory and B4 group orders.)*

---

## 3. Commerce Rules & ETA Formula

- **Pricing & fees (transparent, server-side `Decimal`):**
  - `subtotal = Σ (dish.price * quantity)`
  - `delivery_fee = Decimal("0.00")` if subtotal == 0, else documented flat fee (or `Decimal("0.00")` for strict eval clarity? Let's make it transparent and configurable — e.g. **`DELIVERY_FEE = 0` or `₹25`**; wait — let's check `intents.json`! Intent 1 says *"under 300"*, Intent 13 says *"a dessert under 150"*, and dishes go down to `₹92`! Using a small transparent fee like `delivery_fee = 0.00` when testing or `₹20` + `5% GST` can make `₹140` desserts exceed `₹150` if `preview_order` adds fees unexpectedly — OR we include the exact total in `max_total` filtering! Even cleaner: **document `delivery_fee` and `tax_rate` as env-configurable with transparent breakdown on every preview**, e.g. `delivery_fee = ₹20`, `GST = 5%`, and have `search`/`preview` always check the **complete payable total** against budget so budget is never silently exceeded!).
- **Single-restaurant cart:** Adding a dish from a different restaurant returns a structured conflict (`DIFFERENT_RESTAURANT_IN_CART`) unless `replace_cart=true` is explicitly requested (or user clears/replaces).
- **Cart invalidation:** Every mutation increments `carts.version` and invalidates any unconsumed `order_confirmations` for the old version.
- **Confirmation TTL:** `10 minutes` (`CONFIRMATION_TTL_SECONDS=600`).
- **High-value double confirmation (`> ₹2,000.00`):**
  - First call to `preview_order` returns `requires_high_value_approval: true`, `confirmation_id`, and `status: "AWAITING_CONFIRMATION"`.
  - Calling `place_order(confirmation_id)` before `high_value_approved` is `true` returns `HIGH_VALUE_APPROVAL_REQUIRED` (no order created).
  - User must explicitly confirm a second time (`approve_high_value_order` helper tool or explicit `high_value_confirmed=True` **only** after the first confirmation stage transitions to `CONFIRM_HIGH_VALUE` in deterministic server state!).
- **ETA formula (transparent estimate):**
  - Haversine great-circle distance `d_km` between user `(lat, lng)` (or city centroid if user coordinates are not set) and restaurant `(lat, lng)`.
  - Road factor `1.3×`, average urban speed `25 km/h` → `travel_minutes = ceil((d_km * 1.3 / 25.0) * 60) + 3` (pickup/handoff buffer).
  - `eta_minutes = dish.prep_minutes + travel_minutes`.
  - Always labelled `eta_source: "estimated_haversine"` in API/MCP responses.
- **Order lifecycle simulator (restart-safe):**
  - Transitions driven purely from elapsed time since `placed_at` (no fragile in-memory `sleep` tasks!):
    - `0–20s`: `PLACED`
    - `20–50s`: `ACCEPTED`
    - `50–90s`: `PREPARING`
    - `90–140s`: `OUT_FOR_DELIVERY`
    - `≥140s`: `DELIVERED`
  - Synced lazily on read/SSE poll and persisted into `orders.status` + `order_status_events` so restarts never lose or reset progress.
  - **Cancellation eligibility:** Permitted **only** in `PLACED` or `ACCEPTED`. Rejected in `PREPARING`, `OUT_FOR_DELIVERY`, `DELIVERED`, or already `CANCELLED`.

---

## 4. Exact MCP Tool Contracts (`/mcp`, Streamable HTTP, Bearer Auth)

All 8 required tools derive `user_id` strictly from the validated `Authorization: Bearer <token>` header (never from LLM arguments) and return consistent structured Pydantic objects (`{ok, data, error}`).

### Required 8 Tools (exact names preserved)

1. **`search_restaurants`**
   - Inputs (all optional): `query: str | None`, `city: str | None`, `cuisine: str | None`, `diet: Literal["veg","jain","eggetarian","nonveg"] | None`, `exclude_allergens: list[str] | None`, `max_price: int | None`, `min_spice: int | None` (0–5), `max_spice: int | None` (0–5), `min_rating: float | None`, `max_eta_minutes: int | None`, `open_only: bool = True`, `limit: int = 10` (1–30).
   - Output: Matching restaurants with `id`, `name`, `city`, `cuisine`, `rating`, `is_open`, `open_hours`, `price_band`, `estimated_eta_minutes`, `eta_source`, `distance_km`, `matching_dish_count`, `sample_dishes` (top matching safe dishes with ID, name, price, spice, veg_type, jain_friendly, allergens, prep_minutes). **Sanitized:** excludes untrusted raw `description` from agent-facing structured summary (or places it under explicitly flagged `untrusted_description` if needed — excluding by default neutralizes prompt injection cleanly while still allowing adversarial tests against injected payloads!).
   - Profile defaults: Automatically enforces the authenticated user's profile `diet`, `allergens`, and `city` (if omitted) so allergies/diet cannot be silently dropped!
2. **`get_menu`**
   - Inputs: `restaurant_id: str`, optional `query: str | None`, `max_price: int | None`, `min_spice: int | None`, `max_spice: int | None`, `include_unsafe: bool = False`.
   - Output: Restaurant metadata (`id`, `name`, `city`, `cuisine`, `is_open`, `open_hours`, `rating`, `estimated_eta_minutes`, `eta_source`) + categorized dish list (`id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `allergens`, `price`, `prep_minutes`, `rating`, `is_available`, `safety_status`, `safety_reasons`). Unsafe dishes are excluded by default so the agent only sees compliant options; if a user specifically asks for an unsafe dish (e.g., *"prawn curry"*), the tool explains why it is blocked.
3. **`add_to_cart`**
   - Inputs: `dish_id: str`, `quantity: int = 1` (must be `>= 1`, `<= 50`), `replace_cart: bool = False`.
   - Output: Updated cart summary (items, restaurant, `subtotal`, `delivery_fee`, `tax_amount`, `total_amount`, `active_budget`, `budget_remaining`, `cart_version`) or structured error (`DISH_NOT_FOUND`, `RESTAURANT_CLOSED`, `DIET_VIOLATION`, `ALLERGEN_VIOLATION`, `DIFFERENT_RESTAURANT_IN_CART`, `BUDGET_EXCEEDED`, `VALIDATION_ERROR`).
4. **`view_cart`**
   - Inputs: *(none)*.
   - Output: Full cart state for authenticated user (`items`, `restaurant`, server-calculated breakdown, `active_budget`, `budget_remaining`, `cart_version`, `has_valid_confirmation`).
5. **`preview_order`**
   - Inputs: optional `active_budget: float | None` (only to tighten or explicitly record request budget; never increases beyond profile budget without user approval flag in web agent).
   - Output: Revalidated cart summary, exact payable total breakdown, `estimated_eta_minutes`, `delivery_address`, `confirmation_id`, `expires_at`, `cart_version`, `requires_high_value_approval` (`true` if total `> ₹2,000`), `status` (`"AWAITING_CONFIRMATION"`).
6. **`place_order`**
   - Inputs: `confirmation_id: str`, optional `high_value_confirmed: bool = False`.
   - Output: Atomically consumes confirmation, creates order & `PLACED` event, clears cart, returns `order_id`, `status`, `total_amount`, `estimated_eta_minutes`, `placed_at`, `items`. Rejects missing/invalid/expired/reused/cross-user/stale-cart/unapproved->₹2,000 calls.
7. **`track_order`**
   - Inputs: `order_id: str`.
   - Output: Synced live order status, `estimated_eta_minutes`, `can_cancel`, ordered `items`, and timestamped `events` timeline. Scoped strictly to authenticated user.
8. **`cancel_order`**
   - Inputs: `order_id: str`, optional `reason: str | None`.
   - Output: Cancels order if status in `{"PLACED", "ACCEPTED"}`, logs `CANCELLED` event, returns updated order. Rejects invalid state or cross-user order ID.

### Optional Helper Tools (additive — do NOT replace any of the 8 above)

- `update_cart_item(dish_id: str, quantity: int)` — updates quantity (or removes if `quantity == 0`) cleanly for *"make it two"* and *"remove it"*.
- `remove_from_cart(dish_id: str)` — removes item cleanly.
- `clear_cart()` — empties cart (useful for switching restaurants/starting over).
- `set_order_budget(budget: float)` — records explicit request-specific budget (when user says *"under ₹300"*).
- `confirm_high_value_order(confirmation_id: str)` — records the mandatory **second** explicit approval in DB for orders `> ₹2,000` (cannot be satisfied by the initial confirmation alone).

---

## 5. Deployment Plan (Target Uptime Through 31 January 2027)

- **Database:** Neon Serverless PostgreSQL (free tier persists reliably across restarts, HTTPS/TLS enforced).
- **Backend + MCP:** Render Web Service or Railway (Python Docker container running `uvicorn`, Streamable HTTP + SSE support verified in Phase 6; note free-tier Render cold-start latency — we will document trade-offs clearly before user chooses).
- **Frontend:** Vercel (static Vite React build over HTTPS, environment variable `VITE_API_BASE_URL`).
- No paid purchases will be made without explicit user approval.

---

## 6. Phase-by-Phase Roadmap

- **Phase 0 (Current):** Dataset inspection, analysis, test matrix, requirements tracker, implementation plan. **→ Wait for approval.**
- **Phase 1 — Foundation:** Git init, repo skeleton, `backend/.venv`, Alembic + PostgreSQL models, idempotent seed script (`120` restaurants / `3,000` dishes), auth (Argon2id + JWT), profile API, `POST /api/eval/token`, frontend Vite+React+Tailwind scaffold, tests.
- **Phase 2 — Commerce Engine & Guardrails:** Restaurant/menu search & filters, Haversine ETA, cart CRUD (`Decimal` math), allergen alias normalization, diet/budget/>₹2,000 guardrails, confirmation tokens, order placement, restart-safe lifecycle simulator, cancellation, comprehensive pytest suite.
- **Phase 3 — Remote MCP Server:** Official `mcp` SDK Streamable HTTP at `/mcp`, bearer auth middleware, exact 8 required tools (+ helpers), real MCP Python client verification, all 18 adversarial security tests.
- **Phase 4 — Genie AI Agent & Frontend:** `google-genai` manual function calling via real `/mcp`, deterministic multi-turn & confirmation state machine, SSE streaming + real tool trace, complete responsive React UI (Auth, Profile, 3-column Genie Chat + Live Cart, Order Tracking, MCP Developer Guide).
- **Phase 5 — Evaluations & Enhancements:** `scripts/run_evals.py` running all 40 official intents, JSON + Markdown reports, document & fix at least 1 real failure, G1–G3 good-to-haves, prioritized bonus features (Voice, Hinglish, Time-based suggestions, Group orders).
- **Phase 6 — Production Deployment & Docs:** Neon + Backend + Vercel deployment, live `/mcp` & `/api/eval/token` & incognito tests, complete `README.md`, `ARCHITECTURE.md`, `AI_USAGE_LOG.md`, `INTERVIEW_GUIDE.md` (English + Telugu-English), final verification.
