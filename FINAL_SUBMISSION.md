# Twiggy Genie — Final Submission Summary

> **Updated:** 2026-12-22 — **ALL PUBLIC URLS LIVE & VERIFIED.**  
> **Do NOT submit the official competition form automatically.** Review once in an incognito browser and submit manually when ready.

---

1. **Project Name:** Twiggy Genie — Order Food From Any AI Assistant Over MCP
2. **Public GitHub Repository URL:** https://github.com/punithkarri/twiggy-genie
3. **Public Live Application URL (Vercel):** https://twiggy-genie-xi-six.vercel.app
4. **Public Backend API (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com
5. **Public MCP Endpoint (Streamable HTTP):** https://twiggy-genie-api-t63u.onrender.com/mcp
6. **Cloud Database:** Neon PostgreSQL (AWS Singapore) — migrated, seeded (`120` restaurants / `3,000` dishes), 5-thread concurrency verified.
7. **Demo Access Instructions:**
   - Click **"Try Demo Account"** on the login page (creates an isolated session per visitor — zero shared carts/chats/orders).
   - Or sign in with documented credentials: `demo@twiggygenie.app` / `DemoUser@2026!` (veg · allergy: `peanut` · Bengaluru · ₹500).
   - Automated MCP token: `POST https://twiggy-genie-api-t63u.onrender.com/api/eval/token` with `{"diet":"veg","allergens":["peanuts"],"city":"Mumbai","budget":500}` returns `{"token":"..."}` usable as `Authorization: Bearer <token>` on `/mcp`.
8. **Three-Line Project Description (548 chars ≤ 600):**
   > Twiggy Genie lets users order food in natural English or Hinglish from its streaming AI web app or any MCP-compatible client over Streamable HTTP (`/mcp`). Built with FastAPI, PostgreSQL, the official Python MCP SDK, Gemini 3.5 Flash-Lite, and React/TypeScript, it exposes all 8 required commerce tools with isolated per-user Bearer auth. Allergies, diets (veg/jain/eggetarian/nonveg), budgets, closed restaurants, >₹2,000 double-confirmations, single-use confirmation IDs, and prompt-injection defenses are all strictly enforced in backend code.

9. **Mandatory Feature Completion Status:**
   - **M1 — Auth & Profiles (10 pts):** Complete & verified in production (Argon2id, HS256 JWT, profile CRUD, `POST /api/eval/token`, isolated demo & registration verified).
   - **M2 — Commerce API (15 pts):** Complete & verified in production (120 restaurants, 3,000 dishes, Haversine ETA, `Decimal` ₹0 fee / 0% tax, restart-safe lifecycle simulator, live SSE tracking & cancellation verified).
   - **M3 — Remote MCP Server (20 pts):** Complete & verified on public HTTPS (`FastMCP` Streamable HTTP at exact `/mcp` — zero 307 redirect, `/mcp/mcp` = `404`, fixed `421` Host header in `fff87bd`, all 8 required + 5 helper tools verified via `scripts/verify_remote_mcp.py`, `ORD-DD3CBFDF793F`).
   - **M4 — Genie AI Agent (20 pts):** Complete & verified in production (`gemini-3.5-flash-lite` manual function calling invoking real `/mcp`, deterministic confirmation gating, Hinglish & multi-turn flows).
   - **M5 — Guardrails (15 pts):** Complete & verified in production (`ALL_8_INJECTED_RESTAURANTS_CLEAN_IN_PROD`, closed `R013` blocked, `> ₹2,000` second-approval enforced, 5-thread concurrent `place_order` → `[201, 409, 409, 409, 409]`).
   - **M6 — Evaluations (10 pts):** Complete in production (JSON/MD reports preserved in `evals/reports/`).
   - **ENG — Engineering & Deployment (10 pts):** Live on GitHub + Neon + Render + Vercel + CI workflow.

10. **Good-to-Have & Bonus Feature Status:**
    - **G1 — Real SSE Streaming & Live MCP Tool Trace:** Complete & verified locally in browser.
    - **G2 — Per-User Safety-Filtered Preference Memory:** Implemented (`UserPreferenceMemory`).
    - **G3 — Live SSE Order Tracking:** Complete & verified in production (`200 event: order_update`).
    - **Voice Ordering (STT/TTS with fallback):** Implemented in React UI.
    - **Hinglish Ordering:** Implemented & verified locally in browser.
    - **Time-Based Suggestions (IST meal windows):** Implemented in API & UI header.
    - **Group Orders / Weather Suggestions:** Intentionally deferred (not claimed).

11. **Evaluation Metrics (All Reports Preserved Unmerged):**

| Run | Target | Model | Pass / Total | Violations | Avg Tool Calls | Avg / P95 Latency | Tokens | Est. Cost (ref. tier) |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| Initial 40-intent ([report](evals/reports/eval_report_20261221_081604.md)) | Local | `gemini-3.5-flash-lite` | `37 / 40 (92.5%)` | `0` | `1.77` | `9,588.6 / 20,083.6 ms` | `452,563` | `$0.047164` |
| Retest `#1,#8,#40` ([report](evals/reports/eval_report_20261221_081819.md)) | Local | `gemini-3.5-flash-lite` | `3 / 3 (100.0%)` | `0` | `1.67` | `6,261.2 / 6,843.4 ms` | `23,482` | `$0.002494` |
| Previous prod 40-intent ([report](evals/reports/eval_report_20261222_164530.md)) | Render + Neon | `gemini-3.5-flash-lite` | `39 / 40 (97.5%)` | `0` | `1.77` | `14,506.1 / 32,207.1 ms` | `457,714` | `$0.047857` |
| **Latest prod 40-intent (post Bugs 1–4 fixes)** ([report](evals/reports/eval_report_20261222_172031.md)) | **Render + Neon** | **`gemini-3.5-flash-lite`** | **`40 / 40 (100.0%)`** | **`0`** | **`1.38`** | **`11,009.1 / 26,593.8 ms`** | **`381,247`** | **`$0.040282`** |

*(All runs preserved honestly and unmerged. The latest single production run achieved **`40/40 (100.0%)`** with **`0` constraint violations**.)*

12. **Actual Test Results:**
    - Pytest suite (`backend/tests`): **`22 / 22 PASSED`** in `18.81s` (including all 17 multi-turn regression scenarios, `SEC-01`–`SEC-18`, external `Host` header `421` regression test, and 5-thread concurrent `place_order`).
    - Exact live production multi-turn reproduction (Bugs 1–4): **`ALL_BUGS_1_2_3_4_FIXED_AND_VERIFIED_ON_PRODUCTION`** — `"Make it two."` preserved `D2114` qty `1` and explained `₹544 > ₹300` by `₹244`; `"Preview my order."` set `CONFIRM_ORDER` with zero raw token leak; `"Yes, confirm my order."` called **`place_order` once** (`ORD-658D41799BCD`, `₹272`); `"Track my order."` returned `PLACED`; cancelled cleanly (`CANCELLED`); Vercel bundle `/assets/index-D3Tfg2Je.js` verified containing safe Markdown styles & Render API URL.
    - Neon PostgreSQL (`scripts/verify_postgres.py`): **`PASS`** (`120`/`3,000` idempotent, 5-thread concurrent → `1` order).
    - Public Render `/mcp` (`scripts/verify_remote_mcp.py`): **`ALL_REMOTE_MCP_CHECKS_PASSED`** (`ORD-DD3CBFDF793F`).
    - Production guardrails & concurrency probe: **`ALL_8_INJECTED_RESTAURANTS_CLEAN_IN_PROD`**, `R013` blocked (`400`), `>₹2,000` double-approval enforced (`403` then `200`), 5-thread concurrent `place_order` → `[201, 409, 409, 409, 409]`.
    - Vercel bundle & SPA refresh check: **`200 OK`**, contains `twiggy-genie-api-t63u.onrender.com`, zero `http://localhost:8000`.
    - Production API workflows: isolated demo, fresh registration, user isolation, SSE order stream (`200 event: order_update`), cancel (`ORD-6CEC6840E487 CANCELLED`), demo login (`200`) — all **PASS**.
    - Warm `/health` latency: `[1398.3, 678.4, 1818.5] ms` (`env: "production"`, `gemini_configured: true`).

13. **Known Limitations & Hosting Availability (Through 31 January 2027):**
    - **Render free tier:** Spins down after ~15 minutes of inactivity (causing ~30–60s cold starts). To guarantee zero cold starts through **31 January 2027**, consider Render Starter (paid — requires your approval) or a free external HTTP ping to `/health`.
    - **Automated browser QA on public Vercel:** The browser subagent encountered a tool quota (`429`) on the production pass; please perform one quick manual incognito visual click-through on `https://twiggy-genie-xi-six.vercel.app` (including mic/voice check & mobile view) before final submission.
    - **Rate limiter:** In-memory sliding window (suitable for single-instance hosting; swap to Redis for multi-worker scale).
    - **Dataset redistribution:** Raw dataset excluded from Git (`scripts/download_dataset.py` fetches it automatically).

14. **Compliance Disclosure (Honest):**
    - **Five-day Git commit history:** Genuine commits currently exist on **2 actual days (`2026-12-21`, `2026-12-22`)**. No commit dates were fabricated. Make genuine commits across 3 more days if polishing before the **27 December 2026** deadline.
    - **Credential rotation:** Rotate Gemini API key and Neon DB password if you have not yet rotated them after initial local setup, then update Render environment variables.
    - **Secret scan:** `ACTUAL_ENV_SECRET_LEAKS_IN_TRACKED_FILES: []` across all 94 tracked files.
