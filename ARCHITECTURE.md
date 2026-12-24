# Twiggy Genie — System Architecture

## 1. High-Level System & Deployment Architecture

```mermaid
flowchart LR
    U["Web User (Browser / Mobile)"] -->|"HTTPS"| FE["Vercel Static Frontend (React 18 + TS + Tailwind)"]
    FE -->|"REST + SSE (/api/*)"| BE["Render Web Service — Singapore (FastAPI + Docker)"]
    E["External MCP Client (Inspector / Claude / SDK)"] -->|"Streamable HTTP + Bearer (/mcp)"| MCP["FastMCP Server (8 Required + 5 Helpers)"]
    BE --> AG["Genie Web Agent (google-genai / gemini-3.5-flash-lite)"]
    AG -->|"Official MCP Client + Bearer (/mcp)"| MCP
    BE --> SVC["Shared Service & Guardrail Layer"]
    MCP --> SVC
    AG -->|"HTTPS"| GEM["Google Gemini API (gemini-3.5-flash-lite + 3.1 fallback)"]
    SVC --> SIM["Restart-Safe Lifecycle Simulator"]
    SVC --> DB["Neon PostgreSQL — AWS Singapore (SQLAlchemy 2.x + Alembic)"]
```

**Core architectural principle:** There is **one single source of truth** for business logic and safety enforcement. Neither the Genie Web Agent nor external MCP clients can bypass the shared service layer or touch the database directly.

---

## 2. Database Entity-Relationship Diagram

```mermaid
erDiagram
    users ||--|| user_profiles : "has"
    users ||--|| carts : "owns"
    users ||--o{ orders : "places"
    users ||--o{ conversations : "has"
    users ||--o{ user_preference_memory : "learns"
    restaurants ||--o{ dishes : "serves"
    carts ||--o{ cart_items : "contains"
    dishes ||--o{ cart_items : "referenced_by"
    carts ||--o{ order_confirmations : "generates"
    order_confirmations ||--o| orders : "consumed_by"
    orders ||--o{ order_items : "snapshots"
    orders ||--o{ order_status_events : "tracks"
    conversations ||--o{ conversation_messages : "stores"
```

> **Dataset-driven constraint:** `dishes` intentionally has **no** `UNIQUE(restaurant_id, name)` constraint because the official `twiggy_genie_v1` dataset contains 739 duplicate `(restaurant_id, dish_name)` pairs with distinct `dish.id` values (`D0001`–`D3000`).

---

## 3. MCP Authentication, DNS Rebinding Protection & Request Flow

```mermaid
sequenceDiagram
    participant Client as External Client / Eval Harness / Genie Agent
    participant Auth as POST /api/eval/token (or /api/auth/login)
    participant MW as MCPBearerAuthMiddleware + TransportSecuritySettings
    participant MCP as FastMCP (/mcp)
    participant Svc as Shared Service Layer
    participant DB as Neon PostgreSQL

    Client->>Auth: Request token (diet, allergens, city, budget)
    Auth->>DB: Create isolated user + profile + cart
    Auth-->>Client: { "token": "<JWT>" }
    Client->>MW: POST /mcp (Authorization: Bearer <JWT>)
    MW->>DB: Validate JWT signature, expiry, active user
    alt Missing or invalid token
        MW-->>Client: 401 Unauthorized (no 307 redirect)
    else Untrusted Host header
        MW-->>Client: 421 Misdirected Request
    else Valid token & trusted Host
        MW->>MCP: Set request-scoped ContextVar(user_id)
        MCP->>Svc: Execute typed tool (user_id from token only)
        Svc->>DB: Transactional query / mutation
        Svc-->>MCP: Structured result { ok, data, error }
        MCP-->>Client: JSON-RPC Streamable HTTP response
    end
```

---

## 4. Order Confirmation & High-Value (> ₹2,000) State Machine

```mermaid
sequenceDiagram
    participant User as User
    participant Agent as Genie Web Agent
    participant MCP as /mcp Server
    participant DB as Neon PostgreSQL

    User->>Agent: "Preview my order"
    Agent->>MCP: preview_order()
    MCP->>DB: Revalidate diet, allergens, open status, budget
    MCP->>DB: Insert OrderConfirmation (TTL=10m, cart_version, SHA-256 fingerprint)
    MCP-->>Agent: confirmation_id + requires_high_value_approval
    Note over Agent: Stage = CONFIRM_ORDER or CONFIRM_HIGH_VALUE.<br/>Same-turn place_order blocked in Python!<br/>Raw conf_... token masked in prose & traces.
    Agent-->>User: Show exact summary & ask explicit confirmation
    User->>Agent: "Yes, confirm my order"
    Note over Agent: Redundant preview_order blocked while<br/>approved preview remains valid!
    alt Total > ₹2,000
        Agent->>MCP: confirm_high_value_order(confirmation_id)
        MCP->>DB: Set high_value_approved = true
    end
    Agent->>MCP: place_order(confirmation_id)
    MCP->>DB: Atomic UPDATE ... WHERE consumed_at IS NULL AND invalidated_at IS NULL AND expires_at > now
    MCP->>DB: Insert Order + OrderItems + PLACED event; clear cart; update preference memory
    MCP-->>Agent: Order confirmed (ORD-XXXXXX)
```

---

## 5. Order Lifecycle & SSE Live Tracking

```mermaid
stateDiagram-v2
    [*] --> PLACED : atomic place_order
    PLACED --> ACCEPTED : +15s elapsed
    PLACED --> CANCELLED : user cancels
    ACCEPTED --> PREPARING : +35s elapsed
    ACCEPTED --> CANCELLED : user cancels
    PREPARING --> OUT_FOR_DELIVERY : +65s elapsed
    OUT_FOR_DELIVERY --> DELIVERED : +105s elapsed
    DELIVERED --> [*]
    CANCELLED --> [*]
```

- **Restart safety:** Status progression depends purely on persisted `orders.placed_at` (zero fragile in-memory sleep loops).
- **SSE streaming:**
  - `POST /api/chat/stream` streams real `conversation`, `tool_start`, `tool_end`, `token`, `error`, and `done` events.
  - `GET /api/orders/{order_id}/stream` streams `order_update` and `order_complete` events to the live Orders timeline.

---

## 6. PostgreSQL Transaction & Concurrency Design

- **Atomic single-use consumption:** `place_order` executes:
  ```sql
  UPDATE order_confirmations
  SET consumed_at = :now
  WHERE id = :cid AND user_id = :uid
    AND consumed_at IS NULL AND invalidated_at IS NULL AND expires_at > :now
  ```
  with SQLAlchemy `.execution_options(synchronize_session=False)` (preventing SQLite naive/aware datetime comparison issues while remaining 100% atomic on PostgreSQL) and checks `result.rowcount == 1`, backed by `UNIQUE(confirmation_id)` on `orders`.
- **Verified concurrency:** 5 concurrent threads racing on the exact same `confirmation_id` against live **Render + Neon PostgreSQL (AWS Singapore)** produced `[201, 409, 409, 409, 409]` (exactly **1** order created).
- **Currency precision:** All monetary values use `NUMERIC(10, 2)` and Python `Decimal` (`ROUND_HALF_UP`). Default simulated pricing is `₹0` delivery fee and `0%` tax (configurable via `DELIVERY_FEE` and `TAX_RATE`).

---

## 7. Guardrail Enforcement Matrix

| Threat / Rule | Where Enforced | Mechanism |
| --- | --- | --- |
| Allergen safety | Catalog + Cart + Preview + Place | Alias normalization (`peanuts`→`peanut`, `milk`→`dairy`, `prawns`→`shellfish`) + conservative check |
| Diet safety | Catalog + Cart + Preview + Place | `veg`→`veg`, `jain`→`veg && jain_friendly`, `eggetarian`→`veg\|egg`, `nonveg`→all |
| Closed restaurants | Cart + Preview + Place | Authoritative `restaurants.is_open` check |
| Server-side pricing | Cart + Preview + Place | Python `Decimal`; client prices ignored |
| Budget enforcement | Cart Update + Preview + Agent | `update_cart_item` rejects quantity increases exceeding active budget (leaving cart intact); `set_order_budget` blocks silent increases |
| No silent substitution | Agent Gate + Prompt | `clear_cart` & `add_to_cart(replace_cart=true)` blocked unless user explicitly requested clear/swap/replace |
| Orders > ₹2,000 | Preview + Place + Agent State | Separate `confirm_high_value_order` DB flag required before `place_order` |
| Confirmation replay | Place | Atomic conditional `UPDATE` + `UNIQUE(confirmation_id)` |
| Cart tampering | Cart + Preview + Place | `carts.version` + SHA-256 fingerprint invalidates previews on every mutation |
| Prompt injection | MCP + Agent + Backend | Untrusted restaurant `description` stripped from MCP/agent responses across all 8 injected restaurants; backend owns address, `is_open`, & confirmation |
| DNS rebinding (`/mcp`) | FastMCP `TransportSecuritySettings` | `enable_dns_rebinding_protection=True` with explicit trusted hosts (`localhost`, `127.0.0.1`, `MCP_SERVER_URL` host, `MCP_ALLOWED_HOSTS`) |
| Token/secret hygiene | Global logging + SSE + Chat | `SecretRedactingFilter` + `conf_...` redaction in traces & chat prose |
| XSS / HTML injection | Frontend React | `ReactMarkdown` with explicit safe Tailwind components — **no `rehype-raw` / raw HTML** |
| IDOR / cross-user | REST + MCP | `user_id` derived strictly from validated JWT; demo button creates isolated sessions (`POST /api/auth/demo`) |

---

## 8. ETA Calculation

`eta_minutes = dish.prep_minutes + ceil((haversine_km * 1.3 / 25.0) * 60) + 3`

Always labelled transparently as `estimated_haversine_user_coords` or `estimated_haversine_city_centroid` — never represented as real-time GPS traffic data.

---

## 9. Trade-offs, Hosting & Scalability

- **SQLite dev / Neon PostgreSQL prod:** Zero-config local dev with `PRAGMA foreign_keys=ON` and WAL mode; production uses Neon PostgreSQL (AWS Singapore) with `psycopg3` driver auto-normalization and fast batch seeding.
- **In-memory rate limiting:** Clean for single-instance deployment; swap to Redis for horizontally scaled multi-worker deployments.
- **FastMCP `stateless_http=True`:** Eliminates sticky-session requirements behind cloud proxies.
- **Render free tier:** Spins down after ~15 minutes idle (30–60s cold start). For guaranteed zero-cold-start availability through **31 January 2027**, upgrade to Render Starter or maintain a policy-compliant uptime monitor.
