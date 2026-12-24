# Architecture

## Diagram

```mermaid
flowchart LR
  subgraph Clients
    W[Genie web app<br/>React]
    A[Claude Desktop / Cursor /<br/>MCP Inspector / test harness]
  end
  subgraph "One process, one URL"
    GW{{ASGI gateway<br/>src/main.py}}
    MCP[MCP server<br/>Streamable HTTP, stateless<br/>8 tools, prompts, resources]
    API[Commerce API<br/>FastAPI /api/*]
    AG[Genie agent<br/>policy gates + LLM loop]
    SIM[Order simulator]
    SVC[(service layer:<br/>guardrails, confirmation,<br/>search/ETA, cart, orders)]
  end
  DB[(PostgreSQL / SQLite)]
  LLM[[Any OpenAI-compatible LLM]]

  W -- "/api/*, SSE" --> GW
  A -- "/mcp + bearer token" --> GW
  GW -- "/mcp" --> MCP
  GW -- "everything else" --> API
  MCP -- "HTTP, user's own token forwarded" --> API
  API --> SVC --> DB
  W -- "POST /api/chat" --> AG
  AG -- "MCP client over /mcp, as the user" --> MCP
  AG <--> LLM
  SIM --> DB
```

Key property: **Genie is just another MCP client.** It cannot reach the database or the service layer; whatever it can do, Claude Desktop can do, and whatever the hidden tests try against `/mcp` hits the same rules.

## Request paths

1. **Tool call from any MCP client:** `POST /mcp` → gateway checks the bearer token (401 otherwise) → FastMCP validates the typed input → the tool forwards the *same* bearer token to the Commerce API → `service/*` enforces the rules → typed output.
2. **Genie turn:** `POST /api/chat` → a worker task loads the user's session, runs the clarification check, opens an MCP connection as the user, loads tools, prompts and resources, then loops model ↔ tools with code gates → events are streamed over SSE → session saved.
3. **Order tracking:** time-driven simulator + lazy advance on every read; `GET /api/orders/{id}/events` streams each transition.

## Where each rule lives

| Rule | Enforced in | Why there |
|---|---|---|
| Never add a dish with the user's allergen; never break the diet | `service/guardrails.py`, called by `cart_service.add_item`, re-checked in `cart_view`, `preview_order`, `place_order` | Rechecked at preview and place, so a profile change after adding still blocks. |
| Closed restaurants cannot take orders | `guardrails.assert_restaurant_open` at add, preview, place | A restaurant can close between preview and place. |
| `place_order` needs a valid, unexpired confirmation id | `order_service.place_order` + `order_repository.claim_confirmation` | See below. |
| Ask again above ₹2,000 / over budget | `order_reasons` → `requires_acknowledgement`; `place_order` rejects without `acknowledge=true`; the agent additionally strips `acknowledge` until the server has asked and the user agreed in a later message | Two independent layers. |
| Restaurant text is data | `utils/sanitizer.py` on every description and dish name that leaves the API; flagged in the output | Removes the instruction before any model sees it. No tool can change the address or skip confirmation anyway. |
| Per-user isolation | Every query is scoped by `user.id`; other users' orders and confirmations answer exactly like "not found" | No existence oracle. |
| Wait for an explicit yes | `agent/agent.py::_gate` + `agent/policy.py::is_affirmative` | A model can be talked into anything; the gate cannot. |
| One clarifying question | `policy.needs_clarification` for the two unambiguous cases; the `clarify_rules` prompt for judgement calls; never twice in a row | Deterministic where possible. |

## The confirmation id (why it lives in code)

`preview_order` re-validates the cart, computes the total from database prices, and stores a **Confirmation** row: random id, `user_id`, a SHA-256 over (user, restaurant, items, quantities, unit prices, total, address, coordinates), the reasons needing acknowledgement, and an expiry (10 min). Creating a new preview invalidates older open ones.

`place_order` then checks, in this order: exists *and belongs to this user* → not used → not superseded → not expired → the hash of the **current** cart and address still equals the stored hash → guardrails and open-restaurant still pass → acknowledgement if required → **atomic claim**: `UPDATE confirmations SET used_at=now WHERE id=? AND user_id=? AND used_at IS NULL AND invalidated_at IS NULL`, and only the caller that updates exactly one row creates the order, in the same transaction that clears the cart. Six concurrent placers produce one order (tested, on SQLite and PostgreSQL).

A prompt can be ignored, a model can hallucinate an id, a retrieved restaurant description can try to talk the model into skipping the step. A database row and a hash comparison cannot be persuaded.

## Data model

```
users(id, email*, password_hash, name, address, city, lat, lng, diet, allergens[json], budget, is_eval)
api_tokens(id, token_hash*, user_id→users, kind, expires_at, revoked)           -- only SHA-256 of the token is stored
restaurants(id R001.., name, city, cuisine, description, lat, lng, rating, open_hours, is_open, price_band)
dishes(id D0001.., restaurant_id→restaurants, name, veg_type[veg|egg|nonveg], jain_friendly, spice_level 1-5,
       allergens[json], price, prep_minutes, rating)
carts(id, user_id→users UNIQUE, restaurant_id) ── cart_items(cart_id, dish_id, quantity) UNIQUE(cart_id, dish_id)
confirmations(id cnf_*, user_id, restaurant_id, cart_hash, total, reasons[json], expires_at, used_at, invalidated_at, order_id)
orders(id TW-*, user_id, restaurant_id/name, status, subtotal, delivery_fee, total, address, lat, lng, eta_minutes,
       confirmation_id, created_at) ── order_items (snapshot of name/price) ── order_events(order_id, status, message, at)
chat_sessions(user_id PK, messages[json], turn, pending_cid, pending_turn, ack_asked_turn)  -- agent state between turns
```
Diet semantics: `veg` = veg only; `eggetarian` = veg + egg; `jain` = veg **and** `jain_friendly`; `nonveg` = anything. The `egg` *allergen* is checked separately from `veg_type = egg`.

## MCP surface

- **Tools (exact names):** `search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, track_order, cancel_order`, each with typed input and a typed output schema published as `outputSchema`, and read-only / destructive annotations. Errors come back as `isError` with a stable `error_code` (`allergen_conflict`, `diet_conflict`, `restaurant_closed`, `confirmation_expired`, `acknowledgement_required`, …).
- **Prompts:** `ordering_rules`, `clarify_rules`, `confirm_format`, `hinglish_style`. Genie builds its system prompt from them.
- **Resources:** `twiggy://user/profile`, `user/cart`, `user/usual`, `policy/guardrails`, `cities`. User-scoped resources use the caller's token.
- **Transport:** Streamable HTTP, `stateless_http=True`, `json_response=True`: no server-side sessions, so any instance can answer any request.

## Genie agent

State machine per turn, persisted per user:

1. Clarification check (code). 2. Connect to `/mcp` as the user; read prompts/resources/tools. 3. Model ↔ tool loop (max 10 steps), events streamed: `token`, `tool_call`, `tool_result`, `cart`, `preview`, `order`, `error`, `done`. 4. Gates before each tool call (`place_order`, `cancel_order`, `replace_cart`, `acknowledge`). 5. Tool results are compacted for the model and always valid JSON. 6. Save session; failures of the LLM provider leave the cart untouched and are reported.

**Ask vs act:** act whenever the profile and request let a safe, useful action be taken, and state the assumption; ask (once) only if the request names nothing to search for, refers to something that does not exist, or has two very different readings. The two clear-cut cases are handled in code; the rest is the `clarify_rules` prompt. After asking, the next message is always acted on.

## Search and ETA

`ETA = dish prep minutes + travel`, `travel = haversine(user, restaurant) × 3 min/km + 5 min handoff`. For a restaurant the reported ETA is the fastest *matching* dish. A request like "in 30 minutes" filters dishes by their own ETA. Search returns only dishes that are safe for the caller, and an empty result carries a `hint` naming which one filter to drop.

## Trade-offs (and what I would change at scale)

| Decision | Why | Cost |
|---|---|---|
| MCP mounted in the same process as the API | The tests need `/mcp` and `/api/eval/token` on one URL; one deploy; no cross-service auth | Cannot scale them independently. The tools only use HTTP to the API, so splitting later is a config change (`COMMERCE_API_URL`) |
| MCP tools call the REST API instead of the services | Tools hold zero rules; the user's own token decides identity | One extra in-process hop |
| Opaque, hashed bearer tokens instead of JWT | Revocable, no secret to leak from the token itself | A DB lookup per request |
| Status = pure function of elapsed time | Restart-safe, multi-instance-safe, no queue | Not a real restaurant integration |
| Custom agent loop on the OpenAI-compatible API instead of LangGraph | Provider-agnostic, easy to test with a scripted LLM, the policy gates are plain code | I give up LangGraph checkpoint tooling; state lives in one table |
| `create_all` + idempotent seed, no Alembic | Zero-ops start | A real deployment needs migrations |
| Cross-city carts allowed with a warning | Dataset ids always work for any test profile | A production app would refuse |
| In-memory rate limiter | No extra service | Per instance only |

## Security notes

Passwords: scrypt with per-user salt. Tokens: 256-bit random, stored as SHA-256, expiring, revocable. Secrets only in env vars. Generic login error (no account enumeration). Parameterised SQL via SQLAlchemy. Strict input validation (Pydantic) on every route and tool. Error handler never leaks stack traces. Eval tokens can be switched off with `EVAL_TOKEN_ENABLED=false`.
