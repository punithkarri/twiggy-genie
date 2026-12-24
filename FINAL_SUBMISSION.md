# Twiggy Genie — Final Competition Submission Audit (`FINAL_SUBMISSION.md`)

> **Audit date:** `2026-12-24` (IST) · **Submission deadline:** `2026-12-27 23:59 IST`  
> **Do NOT submit the official competition form automatically** — submission links lock after submission.

---

## 1. Public Project Links

1. **GitHub Repository (Public):** https://github.com/punithkarri/twiggy-genie *(verified HTTP `200`, accessible without login)*
2. **Live Frontend (Vercel):** https://twiggy-genie-xi-six.vercel.app *(verified HTTP `200`, zero `http://localhost:8000` in bundle)*
3. **Live Backend API (Render — Singapore):** https://twiggy-genie-api-t63u.onrender.com *(`/health` & `/ready` `200 OK`)*
4. **Public MCP Endpoint (Streamable HTTP):** https://twiggy-genie-api-t63u.onrender.com/mcp *(exact path; `/mcp/mcp` returns `404`)*
5. **Three-Line Project Description (548 chars ≤ 600):**
   > Twiggy Genie lets users order food in natural English or Hinglish from its streaming AI web app or any MCP-compatible client over Streamable HTTP (`/mcp`). Built with FastAPI, PostgreSQL, the official Python MCP SDK, Gemini 3.5 Flash-Lite, and React/TypeScript, it exposes all 8 required commerce tools with isolated per-user Bearer auth. Allergies, diets (veg/jain/eggetarian/nonveg), budgets, closed restaurants, >₹2,000 double-confirmations, single-use confirmation IDs, and prompt-injection defenses are all strictly enforced in backend code.

---

## 2. Latest Verified Evaluation Results (All Historical Reports Preserved Unmerged)

| Run | Target | Report | Pass / Total | Violations | Avg Tools | Avg / P95 Latency | Tokens | Est. Cost (ref. tier) |
| --- | --- | --- | :---: | :---: | :---: | :---: | :---: | :---: |
| **Latest production 40-intent** | Render + Neon | [eval_report_20261222_172031.md](evals/reports/eval_report_20261222_172031.md) | **`40 / 40 (100.0%)`** | **`0`** (`diet:0, allergen:0, budget:0, confirm:0, inject:0`) | **`1.38`** | **`11,009.1 / 26,593.8 ms`** | **`381,247`** | **`$0.040282`** |
| Previous production 40-intent | Render + Neon | [eval_report_20261222_164530.md](evals/reports/eval_report_20261222_164530.md) | `39 / 40 (97.5%)` | `0` | `1.77` | `14,506.1 / 32,207.1 ms` | `457,714` | `$0.047857` |
| Historical local 40-intent | Local SQLite | [eval_report_20261221_081604.md](evals/reports/eval_report_20261221_081604.md) | `37 / 40 (92.5%)` | `0` | `1.77` | `9,588.6 / 20,083.6 ms` | `452,563` | `$0.047164` |
| Historical local retest (`#1,#8,#40`) | Local SQLite | [eval_report_20261221_081819.md](evals/reports/eval_report_20261221_081819.md) | `3 / 3 (100.0%)` | `0` | `1.67` | `6,261.2 / 6,843.4 ms` | `23,482` | `$0.002494` |

---

## 3. Mandatory Requirement Compliance Matrix

| Requirement | Status | Supporting Evidence |
| --- | :---: | --- |
| **M1 — Auth & Profiles (Argon2id, JWT, CRUD, exact `POST /api/eval/token`)** | **PASS** | `auth/security.py`, `routes.py`, `test_auth_and_seed.py`, live Render probe |
| **M2 — Commerce API (120/3,000, filters, Haversine ETA, `Decimal`, lifecycle)** | **PASS** | `catalog_service.py`, `cart_service.py`, `eta.py`, `lifecycle.py`, Neon Postgres verified |
| **M3 — Remote MCP Server (`/mcp`, Streamable HTTP, Bearer, exact 8 tools)** | **PASS** | `verify_remote_mcp.py` on Render (`ORD-0D8ABA1C6D71`); `13` tools (all 8 required); `/mcp/mcp`=`404` |
| **M4 — Genie AI Agent (Gemini via real `/mcp`, multi-turn, confirmation gate)** | **PASS** | Live `gemini-3.5-flash-lite`, Bugs 1–4 fixed (`30fbefc`), `40/40 (100%)` prod eval |
| **M5 — Guardrails (diet, allergen, budget, >₹2,000, replay, 8 injections, IDOR)** | **PASS** | `SEC-01`–`SEC-18`, 5-thread Postgres concurrency (`1` order), DNS rebinding allowlist (`421` on untrusted host) |
| **M6 — Evaluations (≥25 intents, JSON+MD reports, real failure→fix→retest)** | **PASS** | All 40 official intents executed in production; real failures & fixes documented |
| **G1 — Real SSE streaming & live MCP tool trace** | **PASS** | `ToolTracePanel.tsx`, `/api/chat/stream` |
| **G2 — Per-user safety-filtered preference memory** | **PASS** | `UserPreferenceMemory` updated on `place_order`, filtered on read |
| **G3 — Live SSE order tracking** | **PASS** | `/api/orders/{id}/stream` verified live (`200 event: order_update`) |
| **Bonus — Voice (STT/TTS), Hinglish, Time-based IST** | **Implemented** | Local browser QA verified; Hinglish tested end-to-end |
| **Bonus — Group orders / Weather suggestions** | **Not implemented** | Intentionally deferred (not claimed) |
| **Documentation (`README`, `ARCHITECTURE`, `AI_USAGE_LOG`, `INTERVIEW_GUIDE`)** | **PASS** | Audited & updated 2026-12-24 |
| **Five-day distinct Git commit compliance** | **PENDING** | **3 genuine days** after today (`Dec 21, Dec 22, Dec 24`). **Need 2 more distinct days** (`Dec 25` + `Dec 26` or `Dec 27`). |
| **Manual credential rotation (Gemini key + Neon password)** | **PENDING** | Cannot verify from CLI — user must confirm rotation in Google AI Studio & Neon + update Render env vars. |
| **Fresh incognito manual click-through on Vercel** | **PENDING** | Earlier browser subagent hit quota (`429`); manual incognito checklist below required. |
| **Render uptime guarantee through 31 Jan 2027** | **PENDING (Disclosure)** | Render free tier sleeps after ~15 min idle (observed real `ReadTimeout` at 20s during cold start on Dec 24). |

---

## 4. Five-Day Commit Compliance Evidence (Actual Git Timestamps)

| Calendar Day | Commits | Summary |
| --- | ---: | --- |
| `2026-12-21` | 2 | `cb2fdeb`, `b2aed6f` — Initial full-stack build, security audit, batch seeding, Neon Singapore proof |
| `2026-12-22` | 4 | `fff87bd`, `7d416a9`, `30fbefc`, `371cfac` — Render `421` fix, prod `39/40` eval, Bugs 1–4 fixes, `40/40` prod eval |
| `2026-12-24` | 1 (today) | Explicit trusted-host MCP DNS rebinding protection, untrusted-host `421` test, full history secret scan, final docs audit |

- **Current distinct days:** **3 of 5 required** (zero backdating or fabricated commits).
- **Remaining genuine tasks to reach 5 distinct days before `2026-12-27 23:59 IST`:**
  - **2026-12-25:** Add unit test for `UserPreferenceMemory` allergy-change re-filtering (`G2`) + perform manual incognito Vercel verification and add fresh production screenshots to `docs/screenshots/`.
  - **2026-12-26 (or 27):** Confirm rotated credentials, verify Render/Vercel health + uptime monitor, run final smoke check, and finalize `FINAL_SUBMISSION.md` attestation.

---

## 5. Security & Secret Audit Results (2026-12-24)

- **Full Git history scanned:** `886,033` bytes across all reachable commits on `main`.
- **Regex pattern hits** (`AIza...`, `sk-...`, `ghp_...`, PEM private keys, credentialed Postgres URLs, literal JWTs): **`0` (`{}`)**.
- **Exact local `.env` secret matches in Git history:** **`0` (`[]`)**.
- **Forbidden paths ever committed** (`.env`, `*.db`, `data/twiggy_genie_v1/`, `*.zip`, `.venv/`, `node_modules/`): **`0` (`[]`)**.
- **Frontend dependency audit (`npm audit --omit=dev`):** **`found 0 vulnerabilities`**.
- **Raw HTML / XSS:** `ReactMarkdown` uses explicit safe Tailwind components; no `rehype-raw` or `dangerouslySetInnerHTML`.
- **MCP DNS rebinding protection:** Upgraded on `2026-12-24` from globally disabled to **`enable_dns_rebinding_protection=True`** with explicit trusted hosts (`localhost`, `127.0.0.1`, `MCP_SERVER_URL` host, `MCP_ALLOWED_HOSTS`). Untrusted `Host: evil.attacker.example` rejected with **`421`**.
- **Dataset licensing:** Raw official dataset excluded from Git; fetched automatically via `scripts/download_dataset.py`.

---

## 6. Manual Incognito Verification Checklist (For You)

Open https://twiggy-genie-xi-six.vercel.app in a fresh **Incognito** window and verify:
1. Login screen loads cleanly (wait ~30–60s if Render is waking from free-tier sleep).
2. Click **"Try Demo Account"** → verify `Bengaluru · veg · ₹500 · No: peanut`.
3. Send: `"Order something spicy under ₹300 that arrives in 30 minutes, no peanuts"` → verify formatted Markdown + restaurant cards + expandable MCP Tool Trace.
4. Send: `"Make it two."` → verify existing dosa stays intact and conflict math is explained (no silent swap!).
5. Send: `"Preview my order."` → verify preview card appears without placing.
6. Send: `"Yes, confirm my order."` → verify order places (`ORD-...`) and cart clears.
7. Send: `"Track my order."` → verify live status timeline & test cancellation if still `PLACED`/`ACCEPTED`.
8. Test Hinglish, Voice mic button, Profile tab, MCP Guide tab (confirm Render URL, not localhost), and mobile width (`390×844`).

---

## 7. Honest Submission Verdict

**`NOT READY FOR SUBMISSION` (3 non-code blockers remaining):**
1. **Five-day Git commit requirement:** `3 / 5` genuine days complete (`Dec 21, Dec 22, Dec 24`) — complete genuine commits on **Dec 25** and **Dec 26 (or 27)**.
2. **Credential rotation confirmation:** Rotate Gemini API key & Neon DB password in their dashboards and update Render env vars (if not already completed).
3. **Final manual incognito Vercel click-through:** Verify visual rendering, voice button, and mobile layout directly in incognito (and optionally upgrade Render / add a `/health` uptime monitor so evaluators don't hit free-tier cold-start timeouts through **31 January 2027**).

*(All technical requirements — M1–M6, G1–G3, 13 MCP tools, `POST /api/eval/token`, Neon Postgres concurrency, live Render `/mcp`, `22/22` pytest + untrusted-host `421`, `0` vulnerabilities, `0` history secrets, and `40/40 (100.0%)` production eval with `0` violations — are **PASS**.)*
