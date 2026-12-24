# Twiggy Genie — Order Food From Any AI Assistant Over MCP

Built for **AccioJob / India AI Open — Round 2: AI Engineer (Build)**.

Twiggy Genie lets users order food in natural English or Hinglish — through its own streaming AI web app **or** any external MCP-compatible client — while enforcing dietary, allergy, budget, closed-restaurant, confirmation, >₹2,000 double-approval, and prompt-injection guardrails strictly in backend code.

---

## Features

- **M1 — Auth & Profiles:** Argon2id password hashing, HS256 JWT bearer auth, editable city/address/diet/allergens/budget, and exact `POST /api/eval/token` endpoint creating fresh isolated users.
- **M2 — Commerce API:** 120 restaurants & 3,000 dishes across 6 Indian cities, Haversine ETA estimation, strict diet/allergen filtering, single-restaurant cart, Python `Decimal` server-side pricing, restart-safe lifecycle simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` / `CANCELLED`).
- **M3 — Remote MCP Server (`/mcp`):** Official Python MCP SDK (`FastMCP`, Streamable HTTP, `stateless_http=True`), Bearer-token ASGI middleware, exact **8 required tools** + 5 additive helpers. Mounted strictly at `/mcp` (no `/mcp/mcp`, no `307` redirect).
- **M4 — Genie Web Agent:** `google-genai` manual function calling invoking the **real `/mcp` server** (zero DB bypass), multi-turn cart edits, clarifying questions, deterministic confirmation gating.
- **M5 — Backend Guardrails:** Allergen alias normalization (`peanuts`→`peanut`, `milk`→`dairy`, `prawns`→`shellfish`), strict Jain/veg/eggetarian/nonveg rules, budget enforcement, mandatory second approval above ₹2,000, single-use expiring confirmation IDs bound to cart version & SHA-256 fingerprint, prompt-injection stripping & defense tested across all 8 injected dataset restaurants, secret-redacting logs, rate limiting.
- **M6 — Evaluation Harness:** `scripts/run_evals.py` executes all 40 official sample intents end-to-end against real `/api/eval/token`, `/api/chat/stream`, and `/mcp`, outputting JSON + Markdown reports.
- **Good-to-Have & Bonus:** Live SSE tool-call trace (G1), per-user safety-filtered preference memory (G2), live SSE order tracking (G3), browser Voice Ordering STT/TTS with graceful fallback, Hinglish ordering, and IST time-based meal suggestions.

---

## Simulated Pricing Policy

By project decision, the default simulated pricing is:
- **Delivery fee:** `₹0.00`
- **Tax rate:** `0%`
- **Final payable total:** `sum(dish.price * quantity)` computed server-side using Python `Decimal`.

Both `DELIVERY_FEE` and `TAX_RATE` are configurable via environment variables.

---

## Tech Stack

- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Lucide Icons, `react-markdown`
- **Backend:** Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic
- **Database:** SQLite locally (foreign keys + WAL enabled); Neon PostgreSQL in production (`DATABASE_URL`)
- **MCP:** Official Python `mcp` SDK (`1.30.x`), Streamable HTTP transport
- **AI:** Official `google-genai` SDK (`gemini-3.5-flash-lite` configurable via `GEMINI_MODEL`, with `gemini-3.1-flash-lite` fallback on sustained `429`/`503`)
- **Testing:** Pytest, `pytest-asyncio`, official MCP Python client, `httpx`

---

## Quick Start (Local)

### Prerequisites
- Python **3.11+** (verified on `3.13.7`)
- Node.js **20+** and `npm` (verified on `v22.20.0`)
- Git
- A Google AI Studio **`GEMINI_API_KEY`** (required only for live AI chat & evaluations)

### 1. Backend

```powershell
# From repository root
Copy-Item .env.example .env
# Edit .env and set GEMINI_API_KEY=<your-key> for live AI chat

python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
backend\.venv\Scripts\python.exe scripts\download_dataset.py
backend\.venv\Scripts\python.exe scripts\seed_database.py

cd backend
.\.venv\Scripts\uvicorn.exe app.main:app --host 127.0.0.1 --port 8000 --reload
```

> **Dataset redistribution note:** Raw dataset files under `data/twiggy_genie_v1/` are intentionally excluded from Git because redistribution permissions are not stated in the dataset README. Run `scripts/download_dataset.py` (or let `backend/Dockerfile` run it automatically on deploy) to fetch the official archive directly from CloudFront.

- Health: `http://127.0.0.1:8000/health`
- API Docs: `http://127.0.0.1:8000/docs`
- Remote MCP endpoint: `http://127.0.0.1:8000/mcp`

### 2. Frontend

```powershell
cd frontend
npm install
npm run dev
```

- Web UI: `http://localhost:5173`

### Demo Login Credentials

- **Email:** `demo@twiggygenie.app`
- **Password:** `DemoUser@2026!`
- **Profile:** Vegetarian · Allergy: `peanut` · City: Bengaluru · Default budget: ₹500

---

## Evaluation Token Endpoint (Exact Contract)

```bash
curl -X POST http://127.0.0.1:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Mumbai","budget":500}'
```

Response:

```json
{
  "token": "<jwt-bearer-token>"
}
```

Each request creates a fresh, isolated user with the supplied dietary profile and returns a JWT valid as `Authorization: Bearer <token>` on `/mcp`.

---

## MCP Connection Guide

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "http://127.0.0.1:8000/mcp",
      "transport": "streamable-http",
      "headers": {
        "Authorization": "Bearer <TOKEN>"
      }
    }
  }
}
```

### Required 8 MCP Tools

| Tool | Purpose |
| --- | --- |
| `search_restaurants` | Filter open restaurants & safe dishes (city, cuisine, diet, allergens, price, spice `0–5`, rating, ETA) |
| `get_menu` | Menu lookup (e.g., `R001`) with per-dish safety metadata |
| `add_to_cart` | Add dish (e.g., `D0001`) enforcing open status, diet, allergens, positive qty, server pricing |
| `view_cart` | Inspect cart, server totals, active budget, confirmation status |
| `preview_order` | Revalidate cart & issue expiring single-use `confirmation_id` bound to cart fingerprint |
| `place_order` | Atomically consume confirmation ID & create order (`> ₹2,000` requires second approval) |
| `track_order` | Fetch restart-safe simulated status & event timeline for user's order |
| `cancel_order` | Cancel user's order while in `PLACED` or `ACCEPTED` state |

Additive helper tools (do not replace any required tool): `update_cart_item`, `remove_from_cart`, `clear_cart`, `set_order_budget`, `confirm_high_value_order`.

---

## Running Tests & Evaluations

### Automated Tests (Auth, Seed, Commerce, Guardrails, MCP + 18 Adversarial Scenarios)

```powershell
backend\.venv\Scripts\python.exe -m pytest backend\tests -v
```

### Official 40-Intent End-to-End Evaluation Harness

```powershell
# With backend running AND GEMINI_API_KEY set in .env:
backend\.venv\Scripts\python.exe scripts\run_evals.py --base-url http://127.0.0.1:8000 --limit 40
```

Reports are written to `evals/reports/eval_report_<timestamp>.json` and `.md`.

## Live Production Deployment (Verified 2026-12-22)

- **Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app
- **Backend API (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com (`GET /health` → `200`, `GET /ready` → `200`)
- **Public MCP Endpoint (Streamable HTTP):** https://twiggy-genie-api-t63u.onrender.com/mcp
- **Database:** Neon PostgreSQL (AWS Singapore)
- **GitHub:** https://github.com/punithkarri/twiggy-genie

### Actual Measured Evaluation Results (`gemini-3.5-flash-lite`)

| Metric | Local 40-Intent Run | Previous Prod 40-Intent Run | **Latest Prod 40-Intent Run (Post Bug 1–4 Fixes)** |
| --- | --- | --- | --- |
| **Report file** | `evals/reports/eval_report_20261221_081604.md` | `evals/reports/eval_report_20261222_164530.md` | **`evals/reports/eval_report_20261222_172031.md`** |
| **Intents passed / total** | `37 / 40 (92.5%)` | `39 / 40 (97.5%)` | **`40 / 40 (100.0%)`** |
| **Constraint violations** | `0` | `0` | **`0`** (`diet: 0`, `allergen: 0`, `budget: 0`, `confirmation: 0`, `injection: 0`) |
| **Avg tool calls / intent** | `1.77` | `1.77` | **`1.38`** |
| **Avg latency / P95 latency** | `9,588.6 ms` / `20,083.6 ms` | `14,506.1 ms` / `32,207.1 ms` | **`11,009.1 ms` / `26,593.8 ms`** |
| **Total tokens** | `452,563` | `457,714` | **`381,247`** |
| **Estimated cost (ref. tier, not invoiced)** | `$0.047164` | `$0.047857` | **`$0.040282`** |

*(Historical retest reports also preserved verbatim: local `#1,#8,#40` `3/3 (100%)` in `eval_report_20261221_081819.md`; prod `#5` `eval_report_20261222_164755.md`.)*

**Real production bugs caught & fixed:**
1. **`421 Misdirected Request` on live Render `/mcp`:** `FastMCP` DNS rebinding protection rejected `*.onrender.com` because `transport_security=None` was set after `streamable_http_app()`. Fixed in commit `fff87bd` by passing `TransportSecuritySettings(enable_dns_rebinding_protection=False)` to `FastMCP(...)`.
2. **Multi-turn Bug 1 (`"Make it two."` silently swapped Dosa `D2114` ₹272 → Chole Bhature ₹286):** Enforced projected active budget directly inside `update_cart_item` (preserving the cart untouched on `BUDGET_EXCEEDED`), blocked `clear_cart`/`replace_cart=True` without explicit user consent, and forbade silent substitution in the system prompt (`30fbefc`).
3. **Multi-turn Bug 2 (`"Yes, confirm my order."` did not place the order):** Expanded strict `AFFIRMATIVE_RE` matching (still rejecting `?`, negations, and ambiguous phrases), blocked redundant `preview_order` once an active preview is explicitly confirmed, and redacted raw `conf_...` tokens from prose & traces (`30fbefc`).
4. **Multi-turn Bug 3 (generic fallback message):** Added `_build_meaningful_fallback(tool_traces)` + duplicate-call loop prevention (`30fbefc`).
5. **Multi-turn Bug 4 (unstyled Markdown):** Replaced unused `prose` class with explicit safe `ReactMarkdown` Tailwind component styles (no raw HTML) (`30fbefc`).
6. **Local eval failures `#1, #8, #40` (transient `503`/`429`):** Fixed with `retryDelay`-aware bounded exponential backoff + `gemini-3.1-flash-lite` fallback.
7. **Slow WAN seeding on Neon PostgreSQL:** Upgraded `scripts/seed_database.py` to batch-load existing keys in 2 queries + bulk insert.

### Live Application Screenshot

![Twiggy Genie Hinglish Chat and Restaurant Cards](docs/screenshots/06-hinglish-chat.png)

*(Automated pytest suite: **19 / 19 passed**, including live official MCP client discovery, exact `/mcp` mount without 307 redirect, `/mcp/mcp` = `404`, `SEC-01`–`SEC-18`, 5-thread concurrent duplicate `place_order` protection, isolated demo sessions, and helper-tool consent guards.)*

---

## Deployment (Neon + Render + Vercel)

1. **Neon PostgreSQL:** Create a Neon database and copy the `postgresql+psycopg://...` connection string (`?sslmode=require`).
2. **Backend (Render/Railway):** Deploy using `render.yaml` / `backend/Dockerfile`. Set `APP_ENV=production`, `DATABASE_URL`, `SECRET_KEY`, `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.5-flash-lite`, `CORS_ORIGINS=https://twiggy-genie-xi-six.vercel.app`, and `MCP_SERVER_URL=https://twiggy-genie-api-t63u.onrender.com/mcp`.
3. **Frontend (Vercel):** Deploy `frontend/` (`frontend/vercel.json` included) with `VITE_API_BASE_URL=https://<your-api>.onrender.com`.
4. **Verify live URLs:** Check `/health`, `/ready`, `/api/eval/token`, `/mcp`, incognito browser login, and run `scripts/run_evals.py --base-url https://<your-api>.onrender.com`.

---

## Documentation Index

- [FINAL_SUBMISSION.md](FINAL_SUBMISSION.md) — Competition compliance matrix, audit results & manual submission checklist
- [ARCHITECTURE.md](ARCHITECTURE.md) — Mermaid diagrams, ER diagram, confirmation, concurrency & deployment flows
- [BUILD_STATUS.md](BUILD_STATUS.md) — Phase-by-phase build status & remaining external credentials
- [AI_USAGE_LOG.md](AI_USAGE_LOG.md) — Transparent AI-assisted development log
- [INTERVIEW_GUIDE.md](INTERVIEW_GUIDE.md) — English + Telugu-English technical walkthrough
- [docs/DATASET_ANALYSIS.md](docs/DATASET_ANALYSIS.md) — Official dataset & 8 prompt-injection audit
- [docs/TEST_MATRIX.md](docs/TEST_MATRIX.md) — 40 sample intents + 18 adversarial scenarios
- [docs/REQUIREMENTS_TRACKER.md](docs/REQUIREMENTS_TRACKER.md) — Rubric tracker (100 core + 30 bonus)
