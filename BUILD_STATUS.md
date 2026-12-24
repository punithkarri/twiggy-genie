# Twiggy Genie — Build Status

> Updated: 2026-12-25 (Day 4) | **Production Live — 4/5 Genuine Commit Days After Today's Push**

| Phase | Milestone | Status | Verification |
| --- | --- | --- | --- |
| Phase 0 | Dataset analysis, injection audit, test matrix, architecture | **Complete** | 120 restaurants, 3,000 dishes, 40 intents verified (0 nulls, 0 mismatches) |
| Phase 1 | Foundation (repo, venv, SQLAlchemy/Alembic, seed, auth, profile, `/api/eval/token`) | **Complete** | Idempotent fast-batch seed (`120/3000` then `0/0`) on SQLite & Neon PostgreSQL (AWS Singapore) |
| Phase 2 | Commerce engine, guardrails, confirmations, >₹2,000 approval, lifecycle simulator | **Complete** | `24/24` pytest + Neon PostgreSQL 5-thread concurrent `place_order` (`['PLACED', 'CONFIRMATION_ALREADY_USED' × 4]`, 1 order); `G2` preference-memory allergy/diet re-filtering test added |
| Phase 3 | Remote Streamable HTTP MCP server at exact `/mcp` (8 required + 5 helper tools) | **Complete** | Explicit trusted-host DNS rebinding protection (`enable_dns_rebinding_protection=True` + `MCP_ALLOWED_HOSTS` + `RENDER_EXTERNAL_HOSTNAME`); live `verify_remote_mcp.py` → `ALL_REMOTE_MCP_CHECKS_PASSED` (`ORD-A15572DD56AD`) |
| Phase 4 | Genie AI agent (`gemini-3.5-flash-lite` over real `/mcp`) + React/TS/Tailwind frontend | **Complete** | Empty `**Timeline:**` heading fixed; mobile `OrderTimeline` vertical layout fix; live production browser QA verified `ORD-B85578B946B0` (`PLACED → ACCEPTED → PREPARING → DELIVERED` via SSE); `npm run build` PASS; `npm audit --omit=dev` → `0` vulnerabilities |
| Phase 5 | Official 40-intent evaluations, G1–G3, Bonus (Voice, Hinglish, Time-based) | **Complete** | Historical single unmerged prod 40-intent run: `40/40 (100.0%)`, `0` violations (`eval_report_20261222_172031.md`); final post-fix 40-intent rerun scheduled for **2026-12-26** |
| Phase 6 | GitHub, Neon PostgreSQL (AWS Singapore), Render (Singapore), Vercel, Day 4 audit | **In Progress** | Full Git history secret scan (`952,886` bytes, `0` real secrets); `2026-12-25` makes **4/5** genuine commit days; remaining manual steps below |

## Live URLs
- **GitHub:** https://github.com/punithkarri/twiggy-genie
- **Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app
- **Backend (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com
- **MCP Endpoint:** https://twiggy-genie-api-t63u.onrender.com/mcp

## Remaining Checks for Day 5 (2026-12-26)
- **Five-day Git commit rule (`4/5` distinct days after 2026-12-25 push):** Genuine commits span **2026-12-21**, **2026-12-22**, **2026-12-24**, and **2026-12-25**. One more genuine commit day (**2026-12-26**) satisfies the 5-day rule before the **27 December 2026, 11:59 PM IST** deadline.
- **GitHub Actions CI check:** `backend-tests` failed intermittently on `229d5e3` (`36s`) while `371cfac` passed (`29s`) and `frontend-build` passed; `PRAGMA busy_timeout=30000` was aligned with `timeout=30` in `backend/app/database.py` on 2026-12-25 — confirm green CI after today's push.
- **Credential rotation (`PENDING`):** Rotate Gemini API key and Neon DB password in Google AI Studio & Neon dashboards, update Render env vars, redeploy, and revoke old credentials.
- **Final 40-intent production evaluation (`PENDING`):** Run `scripts/run_evals.py --base-url https://twiggy-genie-api-t63u.onrender.com --limit 40` on **2026-12-26** after rotation & deployment.
- **Quick manual browser check (`PENDING`):** Confirm mobile `OrderTimeline` fix after Vercel redeploys, test live `Cancel Order` within the first 15s (`PLACED`) or via chat, and test browser microphone Voice input/output.
- **Render Free-tier cold starts:** Observed real `502` / wake-up delay after ~10 hours idle on `2026-12-25` (warmed cleanly to `200 OK` on next request). Disclose honestly or add a `/health` uptime monitor / paid plan (with user approval) through **31 January 2027**.
