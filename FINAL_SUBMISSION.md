# Twiggy Genie — Final Submission Summary

> **Status:** Local build, security audit, live Gemini integration, browser QA, and 40-intent evaluation **COMPLETE & VERIFIED**. Public cloud deployment & GitHub push are ready and waiting solely on your **Git email**, **GitHub/Neon/Render/Vercel account authorizations**, and **key rotation** decision.  
> **Do NOT submit the competition form until all public URLs below are populated and verified in an incognito browser.**

---

1. **Project Name:** Twiggy Genie — Order Food From Any AI Assistant Over MCP
2. **Public GitHub Repository URL:** https://github.com/punithkarri/twiggy-genie *(pushed as `main`, commit `cb2fdeb`, 92 files, zero secrets, raw dataset excluded)*
3. **Public Live Application URL (Vercel):** *Pending Vercel deployment (`VITE_API_BASE_URL` configured)*
4. **Public MCP Endpoint (Render/Railway — Singapore):** *Pending backend deployment (`https://<your-api>.onrender.com/mcp`; `render.yaml` configured with `region: singapore`)*
5. **Cloud Database (Neon PostgreSQL — AWS Singapore):** **LIVE, MIGRATED, SEEDED & VERIFIED** (`120` restaurants, `3,000` dishes, idempotent seed, 5-thread concurrent `place_order` → `1 PLACED` + `4 CONFIRMATION_ALREADY_USED`)
5. **Demo Access Instructions:**
   - Click **"Try Demo Account"** on the login page (creates an isolated session per visitor — zero shared carts/chats/orders).
   - Or sign in with documented credentials: `demo@twiggygenie.app` / `DemoUser@2026!` (veg · allergy: `peanut` · Bengaluru · ₹500).
   - For automated MCP evaluation: `POST /api/eval/token` with `{"diet":"veg","allergens":["peanuts"],"city":"Mumbai","budget":500}` returns `{"token":"..."}` usable as `Authorization: Bearer <token>` on `/mcp`.
6. **Three-Line Project Description (≤ 600 chars):**
   > Twiggy Genie lets users order food in natural English or Hinglish from its streaming AI web app or any MCP-compatible client over Streamable HTTP (`/mcp`). Built with FastAPI, PostgreSQL, the official Python MCP SDK, Gemini 3.5 Flash-Lite, and React/TypeScript, it exposes all 8 required commerce tools with isolated per-user Bearer auth. Allergies, diets (veg/jain/eggetarian/nonveg), budgets, closed restaurants, >₹2,000 double-confirmations, single-use confirmation IDs, and prompt-injection defenses are all strictly enforced in backend code.
   *(548 characters)*

7. **Mandatory Feature Completion Status:**
   - **M1 — Auth & Profiles (10 pts):** Complete & verified locally (Argon2id, HS256 JWT, profile CRUD, exact `POST /api/eval/token` contract).
   - **M2 — Commerce API (15 pts):** Complete & verified locally (120 restaurants, 3,000 dishes, Haversine ETA, `Decimal` pricing with ₹0 fee & 0% tax, restart-safe lifecycle simulator).
   - **M3 — Remote MCP Server (20 pts):** Complete & verified locally (`FastMCP` Streamable HTTP at exact `/mcp` — zero 307 redirect, `/mcp/mcp` = `404`, all 8 required tools + 5 helpers verified via official Python MCP client SDK).
   - **M4 — Genie AI Agent (20 pts):** Complete & verified locally (`google-genai` `gemini-3.5-flash-lite` manual function calling invoking real `/mcp`, multi-turn cart/swap/confirm/Hinglish verified in browser).
   - **M5 — Guardrails (15 pts):** Complete & verified locally (`SEC-01`–`SEC-18` + 5-thread concurrent duplicate `place_order` + helper consent guards + 8 prompt-injection restaurants stripped).
   - **M6 — Evaluations (10 pts):** Complete locally (40-intent harness executed with real Gemini & real MCP; JSON/MD reports preserved).
   - **ENG — Engineering & Deployment (10 pts):** Local complete; Dockerfile, `render.yaml`, `vercel.json`, CI workflow, `verify_postgres.py`, `verify_remote_mcp.py`, and docs ready for cloud deployment.

8. **Good-to-Have & Bonus Feature Status:**
   - **G1 — Real SSE Streaming & Live MCP Tool Trace:** Implemented & verified in live browser.
   - **G2 — Per-User Safety-Filtered Preference Memory:** Implemented (`UserPreferenceMemory`).
   - **G3 — Live SSE Order Tracking:** Implemented & verified in live browser (`PLACED → ACCEPTED → PREPARING` without refresh).
   - **Voice Ordering (STT/TTS with fallback):** Implemented in React UI.
   - **Hinglish Ordering:** Implemented & verified in live browser.
   - **Time-Based Suggestions (IST meal windows):** Implemented in API & UI header.
   - **Group Orders / Weather Suggestions:** Intentionally deferred until after production deployment.

9. **Final Local Evaluation Metrics (`gemini-3.5-flash-lite`):**
   - **Initial full 40-intent run** ([eval_report_20261221_081604.md](evals/reports/eval_report_20261221_081604.md)): **`37 / 40` passed (`92.5%`)**, **`0` constraint violations**, avg `1.77` tool calls, avg `9,588.6 ms` / P95 `20,083.6 ms`, `452,563` tokens, estimated cost **`$0.047164`** *(reference tier estimate, not invoiced billing)*.
   - **Failed-intent retest (`#1, #8, #40`)** after retry/backoff + `gemini-3.1-flash-lite` fallback ([eval_report_20261221_081819.md](evals/reports/eval_report_20261221_081819.md)): **`3 / 3` passed (`100.0%`)**, **`0` constraint violations**, avg `1.67` tool calls, avg `6,261.2 ms` / P95 `6,843.4 ms`, `23,482` tokens, estimated cost **`$0.002494`**.
   - *(Note: Initial 37/40 and retest 3/3 are reported honestly as separate runs — never merged to falsely claim a single 40/40 run. Production 40-intent run pending live deployment.)*

10. **Actual Test Results:**
    - Pytest (local SQLite): **`19 / 19 passed`** (`test_auth_and_seed.py`, `test_commerce_and_guardrails.py`, `test_mcp_and_security.py`).
    - Standalone MCP verifier (`scripts/verify_remote_mcp.py`): run against local live server (`127.0.0.1:8000`).
    - Live browser E2E QA (`127.0.0.1:5173`): passed with `0` console errors and `0` failed requests.
    - Frontend build (`npm run build`): passed (`dist/` built cleanly).
    - PostgreSQL 5-thread concurrency test (`scripts/verify_postgres.py`): **PASS on real Neon PostgreSQL (AWS Singapore)** — `1 PLACED`, `4 CONFIRMATION_ALREADY_USED`, `1` order created.
    - Remote MCP verifier (`scripts/verify_remote_mcp.py`) against live backend connected to Neon PostgreSQL: **`ALL_REMOTE_MCP_CHECKS_PASSED`** (`ORD-00359A7DC0D3`).

11. **Known Limitations:**
    - Public cloud URLs, Neon PostgreSQL concurrency run, and public 40-intent eval run are pending account authorizations.
    - Rate limiter is in-memory (suitable for single-instance deployment; swap to Redis for multi-worker horizontal scaling).
    - Browser voice ordering depends on Web Speech API support (graceful text fallback provided).
    - Official dataset raw files are excluded from Git because redistribution permissions are not stated; `scripts/download_dataset.py` fetches them automatically during setup and Docker boot.

12. **Hosting Availability Details:**
    - Target uptime deadline: **31 January 2027**.
    - Note: Render **free** tier spins down after inactivity (causing ~30–60s cold starts), whereas Render Starter / Railway Hobby keeps the server continuously warm. Neon free tier persists data across restarts. No paid plan will be purchased without your approval.

13. **Competition Requirement Checklist:**
    - [x] Built from scratch in new workspace
    - [x] Exact `POST /api/eval/token` contract
    - [x] Exact `/mcp` Streamable HTTP endpoint (no `/mcp/mcp`, no 307)
    - [x] All 8 exact MCP tool names
    - [x] Real Gemini function calling via `/mcp` (no bypass)
    - [x] Zero secrets in staged Git files (`SECRET_HITS: []`)
    - [x] Raw dataset excluded from Git (`scripts/download_dataset.py` provided)
    - [x] Public GitHub repository created & pushed (`https://github.com/punithkarri/twiggy-genie`)
    - [x] Neon PostgreSQL (AWS Singapore) migrated, seeded & concurrency-verified (`scripts/verify_postgres.py`)
    - [ ] Backend deployed over HTTPS on Render/Railway & verified (`scripts/verify_remote_mcp.py`)
    - [ ] Frontend deployed on Vercel & verified in incognito
    - [ ] Production 40-intent evaluation executed against deployed URL

14. **Remaining Compliance & Security Issues (Honest Disclosure):**
    - **Five-day Git commit history:** All implementation & verification work happened on **2026-12-21** (one actual development day). I will **not** fabricate multi-day commit timestamps. Make genuine commits across additional days if continuing to polish before the **27 December 2026** deadline.
    - **Credential rotation recommended:** Rotate your **Gemini API key** (briefly placed in `.env.example` before moving to `.env`) and your **Neon DB password** (briefly echoed in a local diagnostic log line during `.env` formatting diagnosis). Neither secret was committed or pushed to GitHub.
