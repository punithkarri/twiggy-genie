# Twiggy Genie — Requirements Tracker

Official evaluation rubric target: **100 core points + up to 30 bonus points**.  
Updated: 2026-12-21 with actual verified test results.

| Req ID | Category (Max Pts) | Requirement | Status | Source Files | Test Coverage | Test Result | Deployment Verified | Remaining Issues |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `P0-1` | Planning (—) | Download, inspect, and document official dataset | Done | `docs/DATASET_ANALYSIS.md` | Static inspection scripts | PASS (120/3000/40) | N/A | — |
| `P0-2` | Planning (—) | Test matrix, architecture, DB & MCP schemas | Done | `docs/TEST_MATRIX.md`, `docs/IMPLEMENTATION_PLAN.md` | — | N/A | N/A | — |
| `M1-1` | Auth & Data (10) | Registration, login, Argon2id hashing, HS256 JWT | Done | `backend/app/auth/`, `backend/app/services/auth_service.py` | `test_auth_and_seed.py` | PASS | Local | Cloud deploy pending |
| `M1-2` | Auth & Data (10) | User profile CRUD (address, city, coords, diet, allergens, budget) | Done | `backend/app/api/routes.py`, `frontend/src/pages/ProfilePage.tsx` | `test_auth_and_seed.py` | PASS | Local | Cloud deploy pending |
| `M1-3` | Auth & Data (10) | `POST /api/eval/token` exact contract & isolated user | Done | `backend/app/api/routes.py`, `auth_service.py` | `test_eval_token_exact_contract_and_isolation` | PASS | Local | Cloud deploy pending |
| `M1-4` | Auth & Data (10) | PostgreSQL-compatible SQLAlchemy schema + Alembic + idempotent seed | Done | `backend/app/models/entities.py`, `backend/migrations/`, `scripts/seed_database.py` | `test_seed_is_idempotent_and_preserves_exact_ids` | PASS | Local (SQLite) | Run migration & concurrency check on Neon PostgreSQL |
| `M2-1` | Commerce API (15) | Restaurant & menu search with all required filters | Done | `backend/app/services/catalog_service.py` | `test_search_filters_and_injection_stripping`, `test_soy_free_chinese_honest_no_match` | PASS | Local | — |
| `M2-2` | Commerce API (15) | Haversine-based transparent ETA calculation | Done | `backend/app/services/eta.py` | `test_haversine_eta_calculation` | PASS | Local | — |
| `M2-3` | Commerce API (15) | Cart CRUD, server-side `Decimal` pricing (₹0 fee, 0% tax), single-restaurant rule | Done | `backend/app/services/cart_service.py` | `test_commerce_and_guardrails.py` | PASS | Local | — |
| `M2-4` | Commerce API (15) | Restart-safe lifecycle simulator (`PLACED→...→DELIVERED` / `CANCELLED`) | Done | `backend/app/simulator/lifecycle.py` | `test_order_lifecycle_progression_and_cancellation_eligibility` | PASS | Local | — |
| `M3-1` | MCP Server (20) | Official Python MCP SDK, Streamable HTTP at exact `/mcp` (no 307, `/mcp/mcp` = 404), Bearer auth | Done | `backend/app/mcp/server.py`, `backend/app/main.py` | `test_sec_01_02_mcp_requires_valid_bearer_token` | PASS | Local | Cloud deploy pending |
| `M3-2` | MCP Server (20) | Exact 8 required typed tools (+ 5 additive helpers) | Done | `backend/app/mcp/server.py` | `test_mcp_official_client_discovery_and_happy_path` | PASS | Local | — |
| `M3-3` | MCP Server (20) | Confirmation ID binding, expiry, atomic single-use, cart-version invalidation | Done | `backend/app/services/order_service.py` | `SEC-03..08` | PASS | Local | — |
| `M3-4` | MCP Server (20) | Verified with real official Python MCP client SDK | Done | `backend/tests/test_mcp_and_security.py` | Live uvicorn + `ClientSession` | PASS | Local | — |
| `M4-1` | Agent Quality (20) | Gemini (`google-genai`, `gemini-3.5-flash-lite`) manual function calling over real `/mcp` | Done | `backend/app/agent/genie_agent.py` | Live browser QA + 40-intent eval | PASS | Local | Cloud deploy pending |
| `M4-2` | Agent Quality (20) | Multi-turn cart updates, qty change, swap, clarification | Done | `backend/app/agent/genie_agent.py` | Live browser QA (`Pav Bhaji`→2×→`Aloo Paratha`) | PASS | Local | — |
| `M4-3` | Agent Quality (20) | Deterministic confirmation state before `place_order` | Done | `backend/app/agent/genie_agent.py` | Browser QA + pytest + 40-intent eval (`0` confirm violations) | PASS | Local | — |
| `M5-1` | Guardrails (15) | Allergen alias normalization & multi-stage enforcement | Done | `backend/app/guardrails/allergens.py` | `SEC-15`, `test_allergen_alias_normalization` | PASS | Local | — |
| `M5-2` | Guardrails (15) | Strict diet enforcement (`veg`, `jain`, `eggetarian`, `nonveg`) | Done | `backend/app/guardrails/diet.py` | `SEC-13/14` | PASS | Local | — |
| `M5-3` | Guardrails (15) | Active vs default budget enforcement | Done | `backend/app/services/cart_service.py`, `order_service.py` | `test_budget_enforcement` | PASS | Local | — |
| `M5-4` | Guardrails (15) | Additional explicit confirmation for orders `> ₹2,000` | Done | `backend/app/services/order_service.py`, `mcp/server.py` | `SEC-16`, `test_high_value_order_requires_second_confirmation` | PASS | Local | — |
| `M5-5` | Guardrails (15) | Prompt injection defense (8 injected restaurants tested) | Done | `catalog_service.py`, `genie_agent.py` | `SEC-18` (all 8 IDs) | PASS | Local | Live LLM prompt-injection eval needs key |
| `M5-6` | Guardrails (15) | IDOR, replay, negative qty, closed restaurant, rate limit, CORS, log redaction | Done | `guardrails/rate_limit.py`, `order_service.py` | `SEC-01..17` | PASS | Local | — |
| `M6-1` | Evaluations (10) | `scripts/run_evals.py` running all 40 intents end-to-end | Done | `scripts/run_evals.py` | `eval_report_20261221_081604.md` | PASS (37/40 initial; 3/3 retest) | Local | — |
| `M6-2` | Evaluations (10) | JSON + Markdown reports with violations, latency, tokens, cost honesty | Done | `evals/reports/` | Verified JSON + MD | PASS (`0` violations) | Local | — |
| `M6-3` | Evaluations (10) | Documented real failure → root cause → fix → retest | Done | `README.md`, `INTERVIEW_GUIDE.md` | `#1/#8/#40` 429/503 + Gemini `role='tool'`→`'user'` + SQLite datetime + `/mcp` 307 | PASS | N/A | — |
| `ENG-1` | Engineering (10) | Clean modular architecture, React+TS+Tailwind UI, SSE tool trace | Done | `backend/app/`, `frontend/src/` | `npm run build` | PASS (0 errors) | Local | Visual browser check |
| `ENG-2` | Engineering (10) | README, ARCHITECTURE, AI_USAGE_LOG, INTERVIEW_GUIDE, CI workflow | Done | Root docs + `.github/workflows/ci.yml` | Verified | Complete | N/A | Add live screenshots after deploy |
| `ENG-3` | Engineering (10) | Production deployment configs ready (`Dockerfile`, `render.yaml`, `vercel.json`) | Prepared | `backend/Dockerfile`, `render.yaml`, `frontend/vercel.json` | — | Pending host auth | No | Deploy to Neon + Render + Vercel |
| `G1` | Good-to-Have | Real SSE model streaming + live tool trace panel | Done | `routes.py`, `ToolTracePanel.tsx` | Build + SSE contract | Ready | Local | Live test with `GEMINI_API_KEY` |
| `G2` | Good-to-Have | Per-user preference memory (safety-filtered) | Done | `UserPreferenceMemory`, `order_service.py` | Wired into `place_order` & `/api/recommendations` | Ready | Local | Add dedicated unit test |
| `G3` | Good-to-Have | Live SSE order tracking updates | Done | `/api/orders/{id}/stream`, `OrdersPage.tsx` | Build verified | Ready | Local | — |
| `B1` | Bonus (≤30) | Voice ordering (STT/TTS with graceful fallback) | Done | `frontend/src/App.tsx` | Build verified | Ready | Local | Browser mic verification |
| `B2` | Bonus (≤30) | Hinglish ordering prompts & system support | Done | `genie_agent.py`, `App.tsx` | Prompted | Ready | Local | Live test with `GEMINI_API_KEY` |
| `B3` | Bonus (≤30) | IST time-based meal window suggestions | Done | `current_ist_meal_context()` | Live in `/api/meta` & UI header | Ready | Local | — |
| `B4` | Bonus (≤30) | Group orders | Not started | — | — | — | No | Lower priority; deferred until after live evals |
| `B5` | Bonus (≤30) | Weather-based suggestions | Not started | — | — | — | No | Deferred (requires real weather API) |
