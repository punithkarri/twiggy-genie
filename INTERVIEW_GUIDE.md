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

### 13. Real bug discovered during testing & how it was fixed
- **English:** During pytest verification, `place_order` threw `TypeError: can't compare offset-naive and offset-aware datetimes` on SQLite because SQLAlchemy's default `synchronize_session="evaluate"` tried to compare SQLite's naive `expires_at` in Python against UTC-aware `now`. Switching the atomic `UPDATE` to `execution_options(synchronize_session=False)` + `db.expire(conf)` resolved it cleanly for both SQLite and PostgreSQL. Separately, Starlette's `Mount("/mcp")` emitted `307 Temporary Redirect` for `POST /mcp`; adding an internal path-normalization middleware resolved it so `POST /mcp` returns `200`/`401` directly while `/mcp/mcp` returns `404`.
- **Telugu-English:** Testing appudu SQLite lo offset-naive vs aware datetime compare ayyi `place_order` fail ayyindi. `synchronize_session=False` petti DB level lone atomic update chesam. Alage `/mcp` daggara 307 redirect rakuunda internal path rewrite petti clean 200/401 vachela fix chesam.
