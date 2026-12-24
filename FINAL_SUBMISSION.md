# Twiggy Genie — Final Competition Submission Audit (`FINAL_SUBMISSION.md`)

> **Audit date:** `2026-12-25` (IST — Day 4) · **Submission deadline:** `2026-12-27 23:59 IST`  
> **Do NOT submit the official competition form automatically** — submission links lock after submission.

---

## 1. Public Project Links

1. **GitHub Repository (Public):** https://github.com/punithkarri/twiggy-genie *(verified HTTP `200`, accessible without login)*
2. **Live Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app *(verified HTTP `200`, live browser QA passed)*
3. **Live Backend API (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com *(`/health` & `/ready` `200 OK`, CORS verified for Vercel origin)*
4. **Public MCP Endpoint (Streamable HTTP):** https://twiggy-genie-api-t63u.onrender.com/mcp *(exact path; `/mcp/mcp` returns `404`)*
5. **Three-Line Project Description (548 chars ≤ 600):**
   > Twiggy Genie lets users order food in natural English or Hinglish from its streaming AI web app or any MCP-compatible client over Streamable HTTP (`/mcp`). Built with FastAPI, PostgreSQL, the official Python MCP SDK, Gemini 3.5 Flash-Lite, and React/TypeScript, it exposes all 8 required commerce tools with isolated per-user Bearer auth. Allergies, diets (veg/jain/eggetarian/nonveg), budgets, closed restaurants, >₹2,000 double-confirmations, single-use confirmation IDs, and prompt-injection defenses are all strictly enforced in backend code.

---

## 2. Verified Evaluation Results (All Historical Reports Preserved Unmerged)

| Run | Target | Report | Pass / Total | Violations | Avg Tools | Avg / P95 Latency | Tokens | Est. Cost (ref. tier) |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Latest full 40-intent baseline** | Render + Neon | [eval_report_20261222_172031.md](evals/reports/eval_report_20261222_172031.md) | **`40 / 40 (100.0%)`** | **`0`** (`diet:0, allergen:0, budget:0, confirm:0, inject:0`) | **`1.38`** | **`11,009.1 / 26,593.8 ms`** | **`381,247`** | **`$0.040282`** |
| Previous production 40-intent | Render + Neon | [eval_report_20261222_164530.md](evals/reports/eval_report_20261222_164530.md) | `39 / 40 (97.5%)` | `0` | `1.77` | `14,506.1 / 32,207.1 ms` | `457,714` | `$0.047857` |
| Historical local 40-intent | Local SQLite | [eval_report_20261221_081604.md](evals/reports/eval_report_20261221_081604.md) | `37 / 40 (92.5%)` | `0` | `1.77` | `9,588.6 / 20,083.6 ms` | `452,563` | `$0.047164` |
| Historical local retest (`#1,#8,#40`) | Local SQLite | [eval_report_20261221_081819.md](evals/reports/eval_report_20261221_081819.md) | `3 / 3 (100.0%)` | `0` | `1.67` | `6,261.2 / 6,843.4 ms` | `23,482` | `$0.002494` |

> **Scheduled for Day 5 (`2026-12-26`):** Re-run the full 40-intent production evaluation after Day 4 fixes & credential rotation so the final report reflects the exact submitted production build.

---

## 3. Mandatory Requirement Compliance Matrix (2026-12-25)

| Requirement | Status | Supporting Evidence |
| --- | :---: | --- |
| **M1 — Auth & Profiles (Argon2id, JWT, CRUD, exact `POST /api/eval/token`)** | **PASS** | `auth/security.py`, `routes.py`, `test_auth_and_seed.py`, live Render & browser QA |
| **M2 — Commerce API (120/3,000, filters, Haversine ETA, `Decimal`, lifecycle)** | **PASS** | Neon Singapore `verify_postgres.py` PASS (`120`/`3,000`, 5-thread concurrency → `1` order) |
| **M3 — Remote MCP Server (`/mcp`, Streamable HTTP, Bearer, exact 8 tools)** | **PASS** | Live `verify_remote_mcp.py` PASS on `2026-12-25` (`ORD-A15572DD56AD`, `13` tools, `/mcp/mcp`=`404`, `enable_dns_rebinding_protection=True`) |
| **M4 — Genie AI Agent (Gemini via real `/mcp`, multi-turn, confirmation gate)** | **PASS** | Live browser QA on `2026-12-25` (`ORD-B85578B946B0`): `"Make it two."` preserved `D2114`, `"Yes, confirm my order."` placed once, empty `Timeline:` heading fixed |
| **M5 — Guardrails (diet, allergen, budget, >₹2,000, replay, 8 injections, IDOR)** | **PASS** | `24/24` pytest PASS (incl. `SEC-01`–`SEC-18`, untrusted-host `421`, `G2` preference allergy/diet test) |
| **M6 — Evaluations (≥25 intents, JSON+MD reports, real failure→fix→retest)** | **PASS** *(final rerun Dec 26)* | Baseline `40/40 (100.0%)`, `0` violations; Day 5 rerun planned |
| **G1 — Real SSE streaming & live MCP tool trace** | **PASS** | Verified in live production browser QA |
| **G2 — Per-user safety-filtered preference memory** | **PASS** | `test_preference_memory_respects_updated_diet_and_allergens` added & PASS |
| **G3 — Live SSE order tracking** | **PASS** | Verified live in browser QA (`ORD-B85578B946B0`: `PLACED → ACCEPTED → PREPARING → DELIVERED`) |
| **Bonus — Voice (STT/TTS), Hinglish, Time-based IST** | **Implemented** | Hinglish & mic button verified in prod browser QA; actual mic recording requires manual user check |
| **Documentation (`README`, `ARCHITECTURE`, `AI_USAGE_LOG`, `INTERVIEW_GUIDE`, `BUILD_STATUS`)** | **PASS** | Audited & updated `2026-12-25` |
| **Live browser QA on Vercel (`2026-12-25`)** | **PASS (with 1 fix)** | Full flow passed; mobile `OrderTimeline` overlap fixed in `OrderTimeline.tsx` (re-check post-push) |
| **GitHub Actions CI** | **PENDING** | `frontend-build` passed; `backend-tests` failed intermittently on `229d5e3` (`36s` vs `29s` pass on `371cfac`). Aligned SQLite `busy_timeout=30000` — verify green CI after today's push. |
| **Five-day distinct Git commit compliance** | **PENDING (`4/5`)** | Genuine days: **Dec 21, Dec 22, Dec 24, Dec 25**. **1 more genuine day needed (`Dec 26`).** |
| **Manual credential rotation (Gemini key + Neon password)** | **PENDING** | User must rotate in Google AI Studio & Neon, update Render env vars, redeploy, and revoke old keys. |
| **Render uptime guarantee through 31 Jan 2027** | **PENDING (Disclosure)** | Free tier sleeps after ~15 min idle (observed transient `502` waking from ~10h idle on `2026-12-25`, recovered immediately to `200 OK`). |

---

## 4. Five-Day Commit Compliance Evidence (Actual Git Timestamps)

| Calendar Day | Commits | Summary |
| --- | ---: | --- |
| `2026-12-21` | 2 | `cb2fdeb`, `b2aed6f` — Initial full-stack build, security audit, batch seeding, Neon Singapore proof |
| `2026-12-22` | 4 | `fff87bd`, `7d416a9`, `30fbefc`, `371cfac` — Render `421` fix, prod `39/40` eval, Bugs 1–4 fixes, `40/40` prod eval |
| `2026-12-24` | 1 | `229d5e3` — Explicit trusted-host MCP DNS rebinding protection, untrusted-host `421` test, final audit |
| `2026-12-25` | 1 (today) | Empty `Timeline:` fix, `G2` preference-memory test, SQLite `busy_timeout=30000`, mobile `OrderTimeline` fix, Day 4 QA & verification |

- **Distinct days after today's push:** **4 of 5 required** (zero backdating or fabricated commits).
- **Day 5 (`2026-12-26`) task list to reach `5/5` and submit:**
  1. Confirm Gemini API key & Neon DB password rotated and updated on Render.
  2. Run final full 40-intent production evaluation (`scripts/run_evals.py --base-url https://twiggy-genie-api-t63u.onrender.com --limit 40`) and record exact new report.
  3. Quick manual incognito check: verify mobile `OrderTimeline` fix, test live `Cancel Order` while `PLACED`/`ACCEPTED`, test mic Voice input/output, and capture final clean screenshots.
  4. Verify green GitHub Actions CI run and set up optional `/health` uptime ping (or upgrade Render with approval) through **31 January 2027**.
  5. Commit Day 5 verification evidence, re-check secret scan & live links, then manually submit the official competition form before **2026-12-27 23:59 IST**.

---

## 5. Security & Secret Audit Results (2026-12-25)

- **Full Git history scanned:** `952,886` bytes across all reachable commits on `main`.
- **Real secret matches:** **`0`** (the single regex hit for `postgres_uri_creds` was the literal documentation placeholder `postgresql+psycopg://USER:PASSWORD@HOST/DBNAME?sslmode=require`).
- **Exact local `.env` secret matches in Git history:** **`0` (`[]`)**.
- **Forbidden paths ever committed:** **`0` (`[]`)**.
- **Frontend dependency audit (`npm audit --omit=dev`):** **`found 0 vulnerabilities`**.
- **CORS preflight check:** `access-control-allow-origin: https://twiggy-genie-xi-six.vercel.app` (`200 OK`).

---

## 6. Honest Submission Verdict

**`NOT READY FOR SUBMISSION` (Day 5 + manual actions remaining):**
1. **Five-day Git commit rule:** `4 / 5` genuine days after today's push (`Dec 21, Dec 22, Dec 24, Dec 25`) — complete Day 5 commit on **2026-12-26**.
2. **Credential rotation:** Rotate Gemini API key & Neon DB password in provider dashboards and update Render env vars.
3. **Final post-fix 40-intent production eval & CI check:** Run on **2026-12-26** after rotation + verify green GitHub Actions CI.
4. **Render free-tier uptime decision:** Choose keep-alive monitoring or paid plan (with approval) vs. cold-start disclosure through **31 January 2027**.
