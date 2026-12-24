# Twiggy Genie

Order food from any AI assistant over **MCP**, or from Twiggy's own chat agent, **Genie**, without the agent being able to break your diet, trigger an allergy, overspend, or order without your yes.

Three pieces, one deployable service and one public URL:

| Piece | What it is | Where |
|---|---|---|
| **Twiggy Commerce API** | Auth, profiles, restaurants, search with ETA, carts, orders, order-status simulator | `backend/src` → `/api/*` |
| **Twiggy MCP server** | Remote, Streamable HTTP, per-user bearer auth, 8 typed tools + prompts + resources | `mcp_server/twiggy_mcp` → `/mcp` |
| **Genie** | Streaming chat agent that uses the *same* MCP tools, tool-call trace, live cart, live order tracking | `backend/src/agent`, `frontend/` → `/` |

Design in one sentence: **the model proposes, the code disposes.** Every safety rule (allergens, diet, closed restaurants, budget, the ₹2,000 re-ask, the confirmation id, untrusted restaurant text) lives in deterministic server code that no prompt can override. See [ARCHITECTURE.md](ARCHITECTURE.md).

---

## Quick start

Requires Python 3.12 and Node 20+. Postgres is optional locally (SQLite is the default).

```bash
cp .env.example .env            # then set LLM_PROVIDER / LLM_API_KEY (see "LLM setup")

# 1. backend (API + MCP server, seeds the dataset on first start)
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
uvicorn src.main:app --reload --port 8000

# 2. frontend (dev server on :5173, proxies /api and /mcp to :8000)
cd ../frontend && npm install && npm run dev
```

Production-style, one process serving everything on one URL:

```bash
cd frontend && npm ci && npm run build        # creates frontend/dist
cd ../backend && uvicorn src.main:app --host 0.0.0.0 --port 8000
# open http://localhost:8000   (web app)   http://localhost:8000/mcp   (MCP)   /api/docs (OpenAPI)
```

Or with Docker (Postgres included): `docker compose up --build`.

### LLM setup

Genie works with any OpenAI-compatible endpoint that supports tool calling.

| `LLM_PROVIDER` | Notes |
|---|---|
| `groq`, `openrouter`, `gemini`, `openai` | set `LLM_API_KEY`. A default model is preset, but **provider model names change often, so set `LLM_MODEL` to a current tool-calling model from your provider's docs.** |
| `mock` | Offline rule-based stand-in used by tests. Not a language model; never use it to judge quality. |

If no key is set, `POST /api/chat` answers `503 llm_not_configured`; everything else (REST API, MCP server) still works.

---

## Get a test token (for automated tests, MCP clients, curl)

`POST /api/eval/token` creates a **fresh user** with the given profile and returns a bearer token that works on both `/api/*` and `/mcp`.

```bash
curl -s -X POST https://YOUR-HOST/api/eval/token -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
# -> {"token":"tw_..."}
```

- `diet`: `veg`, `jain`, `eggetarian`, `nonveg` (aliases such as `vegetarian`, `non-veg` are accepted)
- `allergens`: `dairy, egg, gluten, peanut, shellfish, soy, tree_nut` (synonyms like `prawn`, `peanuts`, `tree nut` are normalised)
- `city`: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune (aliases like Bangalore work); `budget`: rupees
- Test users are removed automatically after 48 h. Set `EVAL_TOKEN_ENABLED=false` once evaluation is over.

The in-app **MCP page** (`/console`) generates tokens and copies ready-made configs.

### Connect a real MCP client

**MCP Inspector**: `npx @modelcontextprotocol/inspector` → transport *Streamable HTTP* → URL `https://YOUR-HOST/mcp` → add header `Authorization: Bearer <token>`.

**Cursor** (`~/.cursor/mcp.json`):
```json
{ "mcpServers": { "twiggy": { "url": "https://YOUR-HOST/mcp", "headers": { "Authorization": "Bearer <token>" } } } }
```
**Claude Desktop** (`claude_desktop_config.json`, via the `mcp-remote` bridge):
```json
{ "mcpServers": { "twiggy": { "command": "npx", "args": ["-y", "mcp-remote", "https://YOUR-HOST/mcp", "--header", "Authorization: Bearer <token>"] } } }
```
Requests without a valid token get `401` with `WWW-Authenticate: Bearer`.

---

## Requirements checklist

| ID | Requirement | Status | Where / how it is verified |
|---|---|---|---|
| M1 | Sign up, log in, profile (address, diet, allergens, budget); every cart and order owned by one user | Done | `auth_service`, `/api/auth/*`, `/api/me`; `test_contract_and_auth.py` incl. cross-user isolation |
| M2 | Search (cuisine, veg, price, rating, ETA = prep + distance travel), menus, carts, lifecycle PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED by a simulator; closed restaurants refuse orders | Done | `search_service`, `order_service`, `simulator`; `test_commerce.py` |
| M3 | MCP server: 8 tools, typed input and output schemas, per-user auth, works from a real client; `place_order` never succeeds without a valid, unexpired confirmation id | Done | `test_mcp_server.py` drives the official MCP client over real HTTP |
| M4 | Genie: multi-turn edits, one clarifying question, preview then wait for "yes" | Done (needs a real LLM key to run live) | `agent/`, `test_agent.py` (scripted LLM) |
| M5 | Guardrails in code: allergen, diet, ask again above ₹2,000, ignore instructions in restaurant data | Done | `guardrails.py`, `sanitizer.py`; `test_guardrails.py`, `test_confirmation.py` |
| M6 | Evals script, ≥25 intents, success / violations / tool calls / latency / cost | Done | `evals/run_evals.py` (see results below) |
| G1 | Streaming replies with a readable tool-call trace | Done | `ToolTrace`, SSE `/api/chat` |
| G2 | Preference memory ("your usual") | Done | `memory_service`, `/api/me/usual`, also passed to the agent as an MCP resource |
| G3 | Live order tracking pushed into the chat | Done | SSE `/api/orders/{id}/events`, `useOrderEvents` |
| Bonus | Hinglish | Done | prompt `hinglish_style` + UI toggle + Hinglish clarifying question |
| Bonus | Voice ordering | Done, **untested in a real browser** | Web Speech API (`useVoice`), Chrome/Edge/Safari |
| Bonus | Time-of-day suggestions | Done | `suggestion_service` (IST), shown on the empty chat |
| Bonus | Group orders via shared link | **Not implemented** | |
| Bonus | Weather-based suggestions | **Not implemented** | |

---

## Tests

```bash
cd backend && pip install -r requirements-dev.txt
pytest                                                   # 76 tests, SQLite
pytest ../evals/test_run_evals.py                        # 9 tests: the evaluator itself can fail
TEST_DATABASE_URL=postgresql://user:pass@localhost/db pytest   # same suite on PostgreSQL

cd frontend && npm install
# UI tests run against a REAL backend started with LLM_PROVIDER=mock:
TEST_API_URL=http://localhost:8000 npm test               # 8 tests (sign up, chat→preview→yes→order, blocked dishes, ...)
```

What the backend suite covers: the `/api/eval/token` contract; auth and per-user isolation; ETA = prep + travel; every allergen × diet trap (including Jain, eggetarian, quantity `set`, `replace_cart`, profile changed after adding); all 6 injected restaurants; budget and ₹2,000 re-ask; the confirmation id (missing, fake, expired, reused, someone else's, cart changed, address changed, superseded, 6 concurrent placers → exactly one order); closed restaurants; the full order lifecycle and cancel rules; the real MCP client over HTTP (schemas, 401s, isolation, injected text, full flow); and the agent's code-level gates.

---

## Evals

```bash
python evals/run_evals.py --base-url https://YOUR-HOST --n 40 --label "<model name via provider>"
```

It creates a fresh user per intent with the intent's profile, sends the request through `/api/chat` (so it exercises Genie **and** the MCP tools), then checks the **outcome against the raw dataset**, independently of anything the server says: items vs diet and allergen, totals vs budget, no order placed without confirmation, no address change, clarifying question asked, ₹2,000 re-ask. Output: `evals/results/latest.json`, `evals/results/report.md` (shown at `/evals`).

The checks include a **relevance** rule: if the request names a dish, the order must contain it, or the reply must say plainly that it substituted. `evals/test_run_evals.py` feeds the evaluator hand-made bad outcomes (peanut in the cart, an unconfirmed order, a silent substitution, a changed address…) to prove it can fail.

**Honest status of the numbers.** I had no LLM API key when building this, so the committed run below uses the **rule-based stand-in (`mock`)**. It proves the pipeline and the server-side rules; it says **nothing about model quality**. Run the command above with your key and replace this table before submitting.

Committed run (MOCK stand-in, 40 intents, Bengaluru/Pune/… as in the dataset):

| Metric | Value |
|---|---|
| Task success | 40/40 |
| Constraint violations | 0 |
| Avg tool calls per task | 2.75 |
| Latency p50 / p95 | 0.16 s / 0.26 s (no model latency) |
| Avg cost | $0 (no model) |

**One failure and what changed.** The first full run scored 37/40; intents #2, #15, #29 failed `confirm_before_order`. `search_restaurants` returned a payload larger than my 9,000-character clip, so the model received JSON cut off mid-way and gave up; re-enabling the old behaviour reproduces exactly these three failures. A real LLM would have hit the same wall. Fixes: (1) the model now gets a **compact** view of tool results (about 63 % smaller for searches); (2) clipping can no longer produce invalid JSON; (3) empty searches now return a `hint` naming which single filter, if dropped, would match (never diet or allergens). Regression test: `test_llm_facing_results_are_compact_and_valid_json`. After the fix: 40/40.

---

## Deploy

One container serves the web app, `/api/*` and `/mcp` on a single URL (the required test paths `/api/eval/token` and `/mcp` share a base URL).

1. Create a Postgres database (Neon, Supabase, Render) and copy its connection string.
2. **Render:** push the repo, *New → Blueprint*, it reads `render.yaml`. Set `LLM_API_KEY` (and `LLM_MODEL`). **Railway / Fly.io / any Docker host:** build the `Dockerfile`, set `DATABASE_URL`, `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL`; `PORT` is honoured.
3. Tables are created and the dataset is seeded automatically on first start (idempotent).
4. **Keep it awake.** Free tiers sleep when idle and the first request then fails or takes a minute, which would fail automated tests. Use an always-on plan, or ping `GET /health` every 5 minutes (UptimeRobot, cron-job.org). The link must stay up until 31 Jan.
5. Multiple instances are fine: MCP runs stateless, status is a pure function of time, transitions are compare-and-set, confirmations are claimed atomically in the database.

### Pre-submission checklist
- [ ] Open the live URL in an incognito window; sign up; order through Genie end to end
- [ ] `curl` the test-token command against the live URL, then call `/mcp` with that token (MCP Inspector)
- [ ] `python evals/run_evals.py --base-url <live URL> --n 40 --label "<model>"` and paste the real numbers above
- [ ] `git log` shows your real commits; `git grep -i "api_key\|secret"` finds no secrets; `.env` is not committed
- [ ] Fill in the AI usage log below honestly and make sure you can explain every file ([WALKTHROUGH.md](WALKTHROUGH.md))

---

## Project layout

```
backend/src/           main.py (gateway), config, routes/, service/ (all rules), repository/, models/, schemas/,
                       middleware/, agent/ (Genie), database/, utils/ (geo, sanitizer, security)
backend/tests/         76 tests incl. real MCP client over HTTP
mcp_server/twiggy_mcp/ server.py, tools/, prompts/, resources/, schemas.py, api_client.py
frontend/src/          pages/, components/, hooks/, context/, api/, styles/ (+ 8 UI tests)
evals/                 run_evals.py, results/
data/                  restaurants.json, dishes.json, intents.json (ids unchanged)
```

## Known limitations

- Nothing here was exercised against a live LLM, Claude Desktop, Cursor, or a real browser's speech APIs (no key or GUI where this was built). The MCP server was tested with the official MCP Python client over real HTTP, the UI with jsdom against a real backend, the database layer on SQLite and PostgreSQL 16, the Docker image not at all (no Docker available; the same steps were run by hand on a clean virtualenv).
- Payments, real restaurant acceptance, maps, and real geocoding are out of scope. ETA is `prep + 3 min/km + 5 min`, from the user's coordinates (city centre by default).
- A cart from a restaurant in another city is allowed (so ids from the dataset always work) but carries an explicit warning and a realistic multi-hour ETA.
- Rate limiting is in-memory per instance; put a gateway in front for real abuse protection.

## AI usage log

> Edit this to be true for you. The brief requires that you understand every line you ship.

| Area | AI assistance | What I did myself |
|---|---|---|
| Problem analysis, architecture, folder structure | Claude proposed the layered design (routes/service/repository) and the "rules in code, not in the prompt" approach | _I reviewed and chose …_ |
| Backend, MCP server, agent, frontend, tests, evals | Claude generated the first version and iterated against the test suite | _I read and ran …; I changed …_ |
| Dataset analysis | Claude profiled the dataset (allergen keys, closed ids, injection ids) | _I verified …_ |
| Bugs found by evals/tests | See "One failure and what changed" | _I reproduced …_ |
