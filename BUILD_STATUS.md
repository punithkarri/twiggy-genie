# Twiggy Genie — Build Status

> Updated: 2026-12-24 | **Production Live — Final Audit Complete (3/5 Genuine Commit Days)**

| Phase | Milestone | Status | Verification |
| --- | --- | --- | --- |
| Phase 0 | Dataset analysis, injection audit, test matrix, architecture | **Complete** | 120 restaurants, 3,000 dishes, 40 intents verified (0 nulls, 0 mismatches) |
| Phase 1 | Foundation (repo, venv, SQLAlchemy/Alembic, seed, auth, profile, `/api/eval/token`) | **Complete** | Idempotent fast-batch seed (`120/3000` then `0/0`) on SQLite & Neon PostgreSQL (AWS Singapore) |
| Phase 2 | Commerce engine, guardrails, confirmations, >₹2,000 approval, lifecycle simulator | **Complete** | `22/22` pytest + Neon PostgreSQL 5-thread concurrent `place_order` (`['PLACED', 'CONFIRMATION_ALREADY_USED' × 4]`, 1 order) |
| Phase 3 | Remote Streamable HTTP MCP server at exact `/mcp` (8 required + 5 helper tools) | **Complete** | Explicit trusted-host DNS rebinding protection (`enable_dns_rebinding_protection=True` + `MCP_ALLOWED_HOSTS`); untrusted `Host` returns `421` in pytest; live `verify_remote_mcp.py` → `ALL_REMOTE_MCP_CHECKS_PASSED` (`ORD-0D8ABA1C6D71`) |
| Phase 4 | Genie AI agent (`gemini-3.5-flash-lite` over real `/mcp`) + React/TS/Tailwind frontend | **Complete** | Deployed on Vercel (`https://twiggy-genie-xi-six.vercel.app`); `npm run build` PASS (0 errors); `npm audit --omit=dev` → `0` vulnerabilities |
| Phase 5 | Official 40-intent evaluations, G1–G3, Bonus (Voice, Hinglish, Time-based) | **Complete** | **Latest single unmerged prod 40-intent run: `40/40 (100.0%)`, `0` violations** (`eval_report_20261222_172031.md`); Bugs 1–4 fixed & live-verified (`ORD-658D41799BCD`) |
| Phase 6 | GitHub, Neon PostgreSQL (AWS Singapore), Render (Singapore), Vercel, final audit docs | **In Progress** | Live HTTPS verified (`/health`, `/ready`, CORS, `/mcp`, `/api/eval/token`); full Git history secret scan `0` hits; 3 non-code blockers remain (see below) |

## Live URLs
- **GitHub:** https://github.com/punithkarri/twiggy-genie
- **Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app
- **Backend (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com
- **MCP Endpoint:** https://twiggy-genie-api-t63u.onrender.com/mcp

## Remaining Manual Checks / Non-Code Blockers
- **Five-day Git commit rule (`PENDING` — `3/5` distinct days after 2026-12-24 commit):** Genuine commits span **2026-12-21**, **2026-12-22**, and **2026-12-24**. Two more genuine commit days are needed before **27 December 2026, 11:59 PM IST** (e.g., 2026-12-25 and 2026-12-26/27). Never fabricate timestamps.
- **Credential rotation (`PENDING`):** Rotate Gemini API key and Neon DB password in their provider dashboards and update Render env vars (`0` hits in full Git history, recommended as precaution from local pre-commit setup).
- **Fresh incognito browser verification on Vercel (`PENDING`):** Production browser subagent hit tool quota (`429`). Complete the manual incognito checklist in `FINAL_SUBMISSION.md`.
- **GitHub CI tab (`PENDING` manual check):** Unauthenticated GitHub REST API returned `403` rate-limit; verify green checkmarks at https://github.com/punithkarri/twiggy-genie/actions.
- **Render Free-tier cold starts:** Confirmed live on 2026-12-24 (first request after ~15 min idle timed out at 20s while waking; warm `/health` takes `0.68–1.82s`). Plan keep-alive/uptime monitoring or upgrade (with owner approval) for availability through **31 January 2027**.
