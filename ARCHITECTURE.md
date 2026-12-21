# Twiggy Genie — System Architecture

## 1. High-Level System Architecture

```mermaid
flowchart LR
    U["Web User (React + TS + Tailwind)"] -->|"REST + SSE (/api/*)"| API["FastAPI Commerce API"]
    E["External MCP Client (Inspector / Claude / Python SDK)"] -->|"Streamable HTTP + Bearer (/mcp)"| MCP["FastMCP Server (8 Required Tools + 5 Helpers)"]
    API --> AG["Genie Web Agent (google-genai)"]
    AG -->|"Official MCP Client + Bearer (/mcp)"| MCP
    API --> SVC["Shared Service & Guardrail Layer"]
    MCP --> SVC
    SVC --> SIM["Restart-Safe Lifecycle Simulator"]
    SVC --> DB["SQLAlchemy 2.x (SQLite dev / Neon PostgreSQL prod)"]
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

## 3. MCP Authentication & Request Flow

```mermaid
sequenceDiagram
    participant Client as External Client / Eval Harness / Genie Agent
    participant Auth as POST /api/eval/token (or /api/auth/login)
    participant MW as MCPBearerAuthMiddleware
    participant MCP as FastMCP (/mcp)
    participant Svc as Shared Service Layer
    participant DB as Database

    Client->>Auth: Request token (diet, allergens, city, budget)
    Auth->>DB: Create isolated user + profile + cart
    Auth-->>Client: { "token": "<JWT>" }
    Client->>MW: POST /mcp (Authorization: Bearer <JWT>)
    MW->>DB: Validate JWT signature, expiry, active user
    alt Missing or invalid token
        MW-->>Client: 401 Unauthorized
    else Valid token
        MW->>MCP: Set request-scoped ContextVar(user_id)
        MCP->>Svc: Execute typed tool (user_id from token only)
        Svc->>DB: Transactional query / mutation
        Svc-->>MCP: Structured result { ok, data, error }
        MCP-->>Client: JSON-RPC Streamable HTTP response
    end
```

---

## 4. Order Confirmation & High-Value (> ₹2,000) Sequence

```mermaid
sequenceDiagram
    participant User as User
    participant Agent as Genie Web Agent
    participant MCP as /mcp Server
    participant DB as Database

    User->>Agent: "Order it"
    Agent->>MCP: preview_order()
    MCP->>DB: Revalidate diet, allergens, open status, budget
    MCP->>DB: Insert OrderConfirmation (TTL=10m, cart_version, SHA-256 fingerprint)
    MCP-->>Agent: confirmation_id + requires_high_value_approval
    Note over Agent: Stage set to CONFIRM_ORDER or CONFIRM_HIGH_VALUE.<br/>Same-turn place_order blocked in Python!
    Agent-->>User: Show exact summary & ask explicit confirmation
    User->>Agent: "Yes, confirm"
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

## 5. Order Lifecycle State Diagram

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

Because transitions are calculated from persisted `orders.placed_at`, order status survives backend restarts with zero lost timers.

---

## 6. Guardrail Enforcement Matrix

| Threat / Rule | Where Enforced | Mechanism |
| --- | --- | --- |
| Allergen safety | Catalog + Cart + Preview + Place | Alias normalization (`peanuts`→`peanut`, `milk`→`dairy`, `prawns`→`shellfish`) + conservative check |
| Diet safety | Catalog + Cart + Preview + Place | `veg`→`veg`, `jain`→`veg && jain_friendly`, `eggetarian`→`veg\|egg`, `nonveg`→all |
| Closed restaurants | Cart + Preview + Place | Authoritative `restaurants.is_open` check |
| Server-side pricing | Cart + Preview + Place | Python `Decimal` math; simulated ₹0 delivery & 0% tax; client price ignored |
| Budget enforcement | Cart + Preview | `active_budget` vs `profile.default_budget`; blocks `total > active_budget` |
| Orders > ₹2,000 | Preview + Place + Agent state | Separate `confirm_high_value_order` DB flag required before `place_order` |
| Confirmation replay | Place | Atomic `UPDATE ... WHERE consumed_at IS NULL` + `UNIQUE(confirmation_id)` on `orders` |
| Cart tampering | Cart + Preview + Place | `carts.version` + SHA-256 fingerprint invalidates previews on every mutation |
| Prompt injection | MCP + Agent + Backend | Untrusted restaurant `description` stripped from MCP/agent responses; backend enforces address, confirmation & restrictions |
| IDOR / cross-user | REST + MCP | `user_id` derived strictly from JWT; all cart, confirmation, order & chat queries scoped by `user_id` |
| Log hygiene | Global logging | `SecretRedactingFilter` masks Bearer tokens, API keys, passwords, confirmation IDs |

---

## 7. ETA Calculation

`eta_minutes = dish.prep_minutes + ceil((haversine_km * 1.3 / 25.0) * 60) + 3`

- Uses exact restaurant `lat`/`lng` and user coordinates (or documented city centroid derived from dataset bounds when user coordinates are unset).
- Always tagged transparently as `estimated_haversine_user_coords` or `estimated_haversine_city_centroid` — never presented as live GPS traffic data.

---

## 8. Key Trade-offs & Scalability Path

- **SQLite dev / PostgreSQL prod:** Local development runs zero-config on SQLite with `PRAGMA foreign_keys=ON` and WAL mode; production uses Neon PostgreSQL via `DATABASE_URL` with Alembic migrations. Concurrency stress testing against PostgreSQL (`SELECT ... FOR UPDATE`) is recommended before high-traffic scale.
- **In-memory rate limiting:** Works cleanly for single-instance deployment; swap to Redis for horizontally scaled multi-worker deployments.
- **FastMCP `stateless_http=True`:** Eliminates sticky-session constraints behind cloud load balancers and enables seamless auto-scaling.
