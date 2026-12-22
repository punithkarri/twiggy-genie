# Twiggy Genie — Interview Guide (English + Telugu-English)

---

### 1. Why MCP (Model Context Protocol)?
- **English:** MCP provides a standardized protocol so **any** AI assistant (our Genie web app, MCP Inspector, Claude Desktop, Cursor) can discover and invoke typed tools over one contract instead of building custom REST wrappers per model vendor.
- **Telugu-English:** Simple ga cheppalante, USB-C laanti standard protocol. Oka sari Twiggy Genie MCP server build chesthe, mana web app matrame kaadu — ఏ AI assistant aina (Claude, Cursor, MCP Inspector) same tools use chesi food order cheyochu.

### 2. Why Streamable HTTP (instead of stdio or legacy SSE)?
- **English:** Streamable HTTP works remotely over standard HTTPS, supports stateless horizontal scaling (`stateless_http=True`), carries standard `Authorization: Bearer <token>` headers, and fits cleanly behind Render/Railway/Vercel without spawning local subprocesses.
- **Telugu-English:** `stdio` ante local machine lo matrame pani chesthundi. Kani evaluator remote URL `/mcp` ni test cheyali. Streamable HTTP HTTPS meda pani chesthundi, bearer token auth support chesthundi, cloud deployment ki perfect.

### 3. How does Twiggy Genie prevent `/mcp/mcp` double-mounting?
- **English:** FastMCP's `streamable_http_app()` is configured with `streamable_http_path="/"` and mounted at `"/mcp"`. We also added an internal path-normalization middleware rewriting exact `"/mcp"` to `"/mcp/"` so Starlette doesn't emit a `307 Temporary Redirect`, while `"/mcp/mcp"` cleanly returns `404`.
- **Telugu-English:** FastMCP path ni `"/"` petti FastAPI lo `"/mcp"` daggara mount chesam. Extra middleware `"/mcp"` ni internally `"/mcp/"` ki map chesthundi kabatti redirect (307) kuda raadu, and `"/mcp/mcp"` 404 isthundi.

### 4. How does Gemini select and execute tools?
- **English:** On each turn, Genie connects to the real `/mcp` server via the official MCP Python client, converts each MCP tool's JSON Schema into a Gemini `FunctionDeclaration`, and runs manual function calling (`google-genai`). That lets us emit real SSE tool traces and enforce deterministic confirmation checks before executing `place_order`.
- **Telugu-English:** Automatic function calling badulu manual function calling use chesam. Endukante tool execute avvaka munde confirmation check cheyali, alage frontend ki real-time SSE tool trace pampali.

### 5. How do authentication and user isolation work?
- **English:** Passwords use Argon2id (`pwdlib`). Tokens are signed HS256 JWTs. Both REST dependencies and `MCPBearerAuthMiddleware` derive `user_id` strictly from the validated token (stored per-request in a `ContextVar` for MCP). Tool schemas do **not** accept a `user_id` parameter, eliminating cross-user IDOR by construction.
- **Telugu-English:** Token validate chesi `user_id` ni server lone teesukuntam. LLM gaani client gaani pampina `user_id` ni eppudu trust cheyamu. Anduke oka user inkoka user cart/orders chudaledu.

### 6. Why must confirmation IDs live in backend code (not just the LLM prompt)?
- **English:** LLM prompts can be bypassed by prompt injections or model hallucinations. Storing single-use, expiring (`10 min`) `OrderConfirmation` rows bound to `user_id`, `cart_version`, and a SHA-256 cart fingerprint guarantees that `place_order` can only succeed after a real `preview_order` and explicit user approval.
- **Telugu-English:** Prompt injection vachina LLM mosapovachu, kani database Mosapodu. Preview time lo server random `confirmation_id` isthundi; adi expire ayina, reuse chesina, cart change ayina, leda user vere ayina backend reject chesthundi.

### 7. How is confirmation replay prevented?
- **English:** `place_order` executes an atomic conditional SQL update: `UPDATE order_confirmations SET consumed_at = :now WHERE id = :cid AND user_id = :uid AND consumed_at IS NULL AND invalidated_at IS NULL AND expires_at > :now`, checking `rowcount == 1`, backed by a `UNIQUE(confirmation_id)` constraint on `orders`.
- **Telugu-English:** Single SQL `UPDATE` lo `consumed_at IS NULL` check chestham. Two requests exact same millisecond lo vachina okkati matrame `rowcount == 1` get chesthundi, rendodi immediately reject avuthundi.

### 8. How do we handle orders above ₹2,000?
- **English:** When `preview_order` calculates `total_amount > ₹2,000.00`, it sets `requires_high_value_approval = true` and leaves `high_value_approved = false`. Calling `place_order` returns `403 HIGH_VALUE_APPROVAL_REQUIRED` until the user explicitly triggers a second approval (`confirm_high_value_order`).
- **Telugu-English:** ₹2,000 minchina orders ki normal confirmation saripodu — backend lo separate `high_value_approved` flag true avvali. Extra safety step idi.

### 9. How is prompt injection handled?
- **English:** We audited all 120 restaurants and found **8 injected descriptions** (competitor sabotage, `221B Baker Street` address hijack, and fake pre-approval). Defense in depth: (1) MCP strips untrusted `description` from agent responses; (2) system prompt treats tool outputs as untrusted data; (3) backend owns delivery address, restaurant `is_open`, and confirmation gates.
- **Telugu-English:** 3 layers protection: first, untrusted restaurant descriptions LLM ki pampamu; second, prompt lo data ni instructions ga follow avvoddani cheptham; third, address/confirmation/allergies anni backend lock chesthundi.

### 10. How are allergies & dietary restrictions enforced?
- **English:** Allergen names are normalized via an alias map (`peanuts`→`peanut`, `milk`→`dairy`, `prawns`→`shellfish`). Diet checks map `jain` strictly to `veg_type == 'veg' AND jain_friendly == true` (so non-Jain veg dishes like `Masala Dosa` are blocked for Jain users, and egg dishes like `Chocolate Brownie` are blocked for vegetarians). Checked at search, menu, cart add, cart edit, preview, **and** order placement.
- **Telugu-English:** "peanuts", "groundnuts", "moongfali" anni `peanut` ki normalize chestham. Veg ante pure veg (egg brownie kuda block), Jain ante strict `jain_friendly=true`. Search nunchi place_order varaku prathi step lo re-check chestham.

### 11. How is ETA calculated?
- **English:** `prep_minutes + ceil((haversine_km * 1.3 / 25.0) * 60) + 3` (using user lat/lng or dataset-derived city centroids), transparently labelled `estimated_haversine_*`.
- **Telugu-English:** Restaurant coordinates nunchi user coordinates ki Haversine distance calculate chesi, city traffic speed (25 km/h) + 1.3 road factor + prep time kalipi estimate istham.

### 12. How does the restart-safe order simulator work?
- **English:** Instead of fragile in-memory `asyncio.sleep()` loops that vanish on restart, every order persists `placed_at`. On any `track_order` or SSE poll, `sync_order_lifecycle()` advances `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` strictly from elapsed seconds since `placed_at` and persists `OrderStatusEvent` rows.
- **Telugu-English:** Background timers vadakunda `placed_at` timestamp tho elapsed time calculate chestham. Server restart ayina progress ekkada miss avvadu.

### 13. Real bugs discovered during testing & production QA (and how they were fixed)
- **English:**
  1. **SQLite naive vs. aware datetime crash:** `place_order` threw `TypeError` on SQLite because SQLAlchemy's default `synchronize_session="evaluate"` compared naive `expires_at` against UTC-aware `now`. Fixed with `.execution_options(synchronize_session=False)` + `db.expire(conf)`.
  2. **Starlette `/mcp` 307 redirect:** `Mount("/mcp")` redirected `POST /mcp` → `/mcp/`. Fixed via internal path-normalization middleware (keeping `/mcp/mcp` returning `404`).
  3. **Gemini 3.5 `role="tool"` rejection & `429`/`503` backoff:** Gemini 3.5 requires `role="user"` on `function_response` parts; sustained `429`/`503` failures fixed with `retryDelay`-aware backoff + `gemini-3.1-flash-lite` fallback.
  4. **Render `421 Misdirected Request` on `/mcp`:** `FastMCP`'s default DNS rebinding check rejected `*.onrender.com` because `transport_security=None` was assigned after `streamable_http_app()`. Fixed by passing `TransportSecuritySettings(enable_dns_rebinding_protection=False)` to `FastMCP(...)` (commit `fff87bd`).
  5. **Production multi-turn Bug 1 (`"Make it two."` silently swapped Dosa `D2114` ₹272 → Chole Bhature ₹286):** `update_cart_item` previously deferred budget checks to `preview_order`, so the LLM tried `clear_cart()` + rebuilding the cart. Fixed by enforcing projected active budget directly in `update_cart_item` (preserving the cart untouched on `BUDGET_EXCEEDED`), blocking `clear_cart`/`replace_cart=True` without explicit user consent, and forbidding silent substitution in the system prompt.
  6. **Production multi-turn Bug 2 (`"Yes, confirm my order."` did not place the order):** `AFFIRMATIVE_RE` missed natural phrases like `"Yes, confirm my order"`, causing the deterministic gate to reject `place_order` and triggering a redundant `preview_order`. Fixed with expanded strict confirmation matching (still rejecting `?`, negations, and ambiguous phrases) + blocking redundant `preview_order` once an active preview is explicitly confirmed + masking raw `conf_...` tokens in prose/traces.
  7. **Production multi-turn Bug 3 (generic fallback message):** Built `_build_meaningful_fallback(tool_traces)` + duplicate-call loop prevention so users always see what succeeded, what failed, and next steps.
  8. **Production multi-turn Bug 4 (unstyled Markdown):** `@tailwindcss/typography` wasn't installed, so `prose` did nothing under Tailwind Preflight. Replaced with explicit safe `ReactMarkdown` component styling (`list-disc`, `font-bold`, `whitespace-pre-wrap`, zero raw HTML).
- **Telugu-English:** Real production testing lo 4 pedda bugs dorikayi: (1) "Make it two" annappudu ₹544 > ₹300 ayyi LLM vere dish swap chesesindi — daniki `update_cart_item` lone budget check petti cart ni preserve chesam, `clear_cart` ki user consent lock pettam; (2) "Yes, confirm my order" regex match avvaka `place_order` block ayyindi — strict regex update chesi redundant `preview_order` block chesam; (3) generic fallback badulu meaningful error summary pettam; (4) `prose` class pani cheyakapothe explicit safe `ReactMarkdown` Tailwind components pettam.
