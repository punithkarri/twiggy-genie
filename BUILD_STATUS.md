# Twiggy Genie — Build Status

> Updated: 2026-12-22 | **Production Live & Verified**

| Phase | Milestone | Status | Verification |
| --- | --- | --- | --- |
| Phase 0 | Dataset analysis, injection audit, test matrix, architecture | **Complete** | 120 restaurants, 3,000 dishes, 40 intents verified (0 nulls, 0 mismatches) |
| Phase 1 | Foundation (repo, venv, SQLAlchemy/Alembic, seed, auth, profile, `/api/eval/token`) | **Complete** | Idempotent fast-batch seed (`120/3000` then `0/0`) on SQLite & Neon PostgreSQL |
| Phase 2 | Commerce engine, guardrails, confirmations, >₹2,000 approval, lifecycle simulator | **Complete** | `19/19` pytest + prod 5-thread concurrent `place_order` (`[201, 409, 409, 409, 409]`) |
| Phase 3 | Remote Streamable HTTP MCP server at exact `/mcp` (8 required + 5 helper tools) | **Complete** | Fixed Render `421` (`fff87bd`); live `verify_remote_mcp.py` → `ALL_REMOTE_MCP_CHECKS_PASSED` (`ORD-DD3CBFDF793F`) |
| Phase 4 | Genie AI agent (`gemini-3.5-flash-lite` over real `/mcp`) + React/TS/Tailwind frontend | **Complete** | Deployed on Vercel (`https://twiggy-genie-xi-six.vercel.app`) pointing to Render (`localhost` absent) |
| Phase 5 | Official 40-intent evaluations, G1–G3, Bonus (Voice, Hinglish, Time-based) | **Complete** | **Latest live prod 40-intent run: `40/40 (100.0%)`, `0` violations** (`eval_report_20261222_172031.md`); Bugs 1–4 fixed & live-verified (`ORD-658D41799BCD`) |
| Phase 6 | GitHub, Neon PostgreSQL (AWS Singapore), Render (Singapore), Vercel, docs | **Complete** | Live HTTPS verified; warm latency `678–1,818 ms`; secret scan `0` hits |

## Live URLs
- **GitHub:** https://github.com/punithkarri/twiggy-genie
- **Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app
- **Backend (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com
- **MCP Endpoint:** https://twiggy-genie-api-t63u.onrender.com/mcp

## Remaining Manual Checks / Hosting Notes
- **Render Free-tier cold starts:** Spins down after ~15 min idle (30–60s cold start). Confirm always-on plan or keep-alive strategy for uptime through **31 January 2027**.
- **Automated browser quota:** Local browser E2E QA completed cleanly on 2026-12-21; the production browser subagent hit a tool quota (`429`), so production frontend HTML/JS bundle, CORS, SPA routes, demo/register isolation, SSE stream, and cancel flows were verified directly via HTTP/Python. Please do one quick manual incognito visual click-through on Vercel before submitting.
- **Credential rotation:** Rotate your Gemini API key and Neon DB password in their dashboards (and update Render env vars) if not already completed.
- **Five-day Git commit rule:** Genuine commits currently span **2026-12-21** and **2026-12-22** (2 actual days). Continue making genuine commits if polishing before the **27 December 2026** deadline; never fabricate timestamps.
