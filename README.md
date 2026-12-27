# Twiggy Genie

Order food from any AI assistant over **MCP**, or from Twiggy's own chat agent, **Genie**, without the agent being able to break your diet, trigger an allergy, overspend, or order without your yes.

Three pieces, one deployable service and one public URL:

| Piece | What it is | Where |
|---|---|---|
| **Twiggy Commerce API** | Auth, profiles, restaurants, search with ETA, carts, orders, order-status simulator | `backend/src` → `/api/*` |
| **Twiggy MCP server** | Remote, Streamable HTTP, per-user bearer auth, 8 typed tools + prompts + resources | `mcp_server/twiggy_mcp` → `/mcp` |
| **Genie** | Streaming chat agent that uses the *same* MCP tools, visible tool calls, live cart, live order tracking | `backend/src/agent`, `frontend/` → `/` |

Design in one sentence: **the model proposes, the code disposes.** Every safety rule (allergens, diet, closed restaurants, budget, the ₹2,000 re-ask, the confirmation id, untrusted restaurant text) lives in deterministic server code that no prompt can override. See [ARCHITECTURE.md](ARCHITECTURE.md).

**Live app:** [https://YOUR-LIVE-URL] · **MCP endpoint:** [https://YOUR-LIVE-URL]/mcp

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

### Environment variables

All are documented in [`.env.example`](.env.example). The important ones:

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | SQLite by default; use PostgreSQL in production |
| `LLM_PROVIDER`, `LLM_API_KEY`, `LLM_MODEL` | Language model for Genie (see below) |
| `EVAL_TOKEN_ENABLED` | Keep `true`: the test contract `POST /api/eval/token` depends on it |
| `CONFIRMATION_TTL_SECONDS`, `HIGH_VALUE_THRESHOLD` | Confirmation lifetime (600 s) and the ₹2,000 re-ask limit |
| `SIM_*` | Order-simulator timings in seconds after PLACED |

### LLM setup

Genie works with any OpenAI-compatible endpoint that supports tool calling.

| `LLM_PROVIDER` | Notes |
|---|---|
| `groq`, `openrouter`, `gemini`, `openai` | set `LLM_API_KEY`. A default model is preset, but **provider model names change often, so set `LLM_MODEL` to a current tool-calling model from your provider's docs.** |
| `mock` | Offline rule-based stand-in used by tests. Not a language model; never use it to judge quality. |

Gemini "thinking" models attach a `thought_signature` to each tool call and answer `400` if it is not sent back. Genie captures and replays it (`agent/llm.py`, `agent/agent.py`).

If no key is set, `POST /api/chat` answers `503 llm_not_configured`; the REST API and MCP server still work.

---

## Get a test token (for automated tests, MCP clients, curl)

`POST /api/eval/token` creates a **fresh user** with the given profile and returns a bearer token that works on both `/api/*` and `/mcp`.

```bash
curl -s -X POST https://YOUR-LIVE-URL/api/eval/token -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
# -> {"token":"tw_..."}
```

- `diet`: `veg`, `jain`, `eggetarian`, `nonveg` (aliases such as `vegetarian`, `non-veg` are accepted)
- `allergens`: `dairy, egg, gluten, peanut, shellfish, soy, tree_nut` (synonyms like `prawn`, `peanuts`, `tree nut` are normalised)
- `city`: Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune (aliases like Bangalore work); `budget`: rupees
- Test users are removed automatically after 48 h. Set `EVAL_TOKEN_ENABLED=false` once evaluation is over.

Developer page (test token and MCP configs): open `/console`, or use the link at the bottom of the Profile page. A token can also be created with the curl command above.

## Test logins

1. **Sign up** on the live site with any valid email (for example `you@example.com`) and a password of 8+ characters, then set your diet and allergens on the Profile page.
2. **Demo account** (diet: veg, allergen: peanut, city: Bengaluru, budget: ₹500):
   - Email: `[demo@example.com]`
   - Password: `[demo password]`
3. **Test token for automated tests and MCP clients**: no password, fresh user on every call. See above.

---

## Connect a real MCP client

**MCP Inspector**: `npx @modelcontextprotocol/inspector` → transport *Streamable HTTP* → URL `https://YOUR-LIVE-URL/mcp` → add header `Authorization: Bearer <token>`.

**Cursor** (`~/.cursor/mcp.json`):
```json
{ "mcpServers": { "twiggy": { "url": "https://YOUR-LIVE-URL/mcp", "headers": { "Authorization": "Bearer <token>" } } } }
```
**Claude Desktop** (`claude_desktop_config.json`, via the `mcp-remote` bridge):
```json
{ "mcpServers": { "twiggy": { "command": "npx", "args": ["-y", "mcp-remote", "https://YOUR-LIVE-URL/mcp", "--header", "Authorization: Bearer <token>"] } } }
```
Requests without a valid token get `401` with `WWW-Authenticate: Bearer`.

### Test the MCP server manually

```bash
BASE=https://YOUR-LIVE-URL
T=$(curl -s -X POST $BASE/api/eval/token -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":500}' \
  | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
mcp() { curl -s -X POST $BASE/mcp -H "Authorization: Bearer $T" \
  -H 'Accept: application/json, text/event-stream' -H 'Content-Type: application/json' -d "$1"; }
```

| # | Command | Expected |
|---|---|---|
| 1 | `curl -i -X POST $BASE/mcp -H 'Content-Type: application/json' -d '{}'` | `401` and `WWW-Authenticate: Bearer` |
| 2 | `mcp '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'` | The 8 tools, each with `inputSchema` and `outputSchema` |
| 3 | `mcp '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"add_to_cart","arguments":{"dish_id":"D1201","quantity":2}}}'` | `isError` false, cart total 368 |
| 4 | `mcp '{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"preview_order","arguments":{}}}'` | A `confirmation_id` like `cnf_…` |
| 5 | `place_order` with `"confirmation_id":"cnf_FAKE"` | `isError` true, `confirmation_invalid` |
| 6 | `add_to_cart` with `"dish_id":"D0010"` (a peanut dish) | `isError` true, `allergen_conflict` |
| 7 | `place_order` with the real id from step 4 | Order `PLACED` |
| 8 | `place_order` with the same id again | `confirmation_used` |
| 9 | `mcp '{"jsonrpc":"2.0","id":9,"method":"prompts/list"}'` | 4 prompts |
| 10 | `mcp '{"jsonrpc":"2.0","id":10,"method":"resources/read","params":{"uri":"twiggy://user/profile"}}'` | The token owner's profile |

---

## Requirements checklist

| ID | Requirement | Status | Where / how it is verified |
|---|---|---|---|
| M1 | Sign up, log in, profile (address, diet, allergens, budget); every cart and order owned by one user | Done | `auth_service`, `/api/auth/*`, `/api/me`; `test_contract_and_auth.py` incl. cross-user isolation |
| M2 | Search (cuisine, veg, price, rating, ETA = prep + distance travel), menus, carts, lifecycle PLACED→ACCEPTED→PREPARING→OUT_FOR_DELIVERY→DELIVERED by a simulator; closed restaurants refuse orders | Done | `search_service`, `order_service`, `simulator`; `test_commerce.py` |
| M3 | MCP server: 8 tools, typed input and output schemas, per-user auth, works from a real client; `place_order` never succeeds without a valid, unexpired confirmation id | Done | `test_mcp_server.py` drives the official MCP client over real HTTP |
| M4 | Genie: multi-turn edits, one clarifying question, preview then wait for "yes" | Done | `agent/`, `test_agent.py` |
| M5 | Guardrails in code: allergen, diet, ask again above ₹2,000, ignore instructions in restaurant data | Done | `guardrails.py`, `sanitizer.py`; `test_guardrails.py`, `test_confirmation.py` |
| M6 | Evals script, ≥25 intents, success / violations / tool calls / latency / cost | Done | `evals/run_evals.py`, results in "Evals" below |
| G1 | Streaming replies with a readable tool-call trace | Done | `ToolTrace`, SSE `/api/chat` |
| G2 | Preference memory ("your usual") | Done | `memory_service`, `/api/me/usual`, also passed to the agent as an MCP resource |
| G3 | Live order tracking pushed into the chat | Done | SSE `/api/orders/{id}/events`, `useOrderEvents` |
| Bonus | Hinglish | Done | prompt `hinglish_style` + UI toggle + Hinglish clarifying question |
| Bonus | Voice ordering | Done | Web Speech API (`useVoice`), Chrome / Edge / Safari |
| Bonus | Time-of-day suggestions | Done | `suggestion_service` (IST), shown on the empty chat |
| Bonus | Group orders via shared link | **Not implemented** | |
| Bonus | Weather-based suggestions | **Not implemented** | |

---

## Tests

```bash
cd backend && pip install -r requirements-dev.txt
pytest                                                          # backend suite (SQLite)
pytest ../evals/test_run_evals.py                               # proves the eval checks can fail
TEST_DATABASE_URL=postgresql://user:pass@localhost/db pytest    # same suite on PostgreSQL

cd frontend && npm install
TEST_API_URL=http://localhost:8000 npm test                     # UI tests against a real backend started with LLM_PROVIDER=mock
```

What the backend suite covers: the `/api/eval/token` contract; auth and per-user isolation; ETA = prep + travel; every allergen × diet trap (including Jain, eggetarian, quantity `set`, `replace_cart`, profile changed after adding); all 6 injected restaurants; budget and ₹2,000 re-ask; the confirmation id (missing, fake, expired, reused, someone else's, cart changed, address changed, superseded, 6 concurrent placers → exactly one order); closed restaurants; the full order lifecycle and cancel rules; the real MCP client over HTTP (schemas, 401s, isolation, injected text, full flow); and the agent's code-level gates.

---

## Evals

`evals/run_evals.py` runs the 40 sample intents end to end. For each one it creates a fresh user with the intent's profile, sends the request through `/api/chat` (so it exercises Genie **and** the MCP tools), then checks the outcome against the raw dataset, independently of anything the server reports:

- every item against the user's diet and allergens
- the total against the stated budget
- no order placed without confirmation
- the delivery address unchanged
- one clarifying question when the request is vague
- the ₹2,000 re-ask
- a substituted dish is disclosed, not hidden

`evals/test_run_evals.py` feeds the checker deliberately bad outcomes to prove it can fail.

```bash
python evals/run_evals.py --base-url https://YOUR-LIVE-URL --n 40 --label "[model and provider]"
```

Writes `evals/results/latest.json` and `evals/results/report.md`.

**Latest run:** [date] · **model:** [model name and provider] · **intents:** [40]

| Metric | Result |
|---|---|
| Task success | [x / 40 (y %)] |
| Constraint violations | [n] |
| Average tool calls per task | [n] |
| Latency p50 / p95 | [x s / y s] |
| Average cost per task | [$ amount, or "free tier"] |

Full per-intent table: [`evals/results/report.md`](evals/results/report.md).

**One failure and what I changed.** [Describe a real failing intent from your run: what the agent did, why (from the tool-call trace), what you changed in code or prompt, and the result after the change.]

---

## Deploy

One container serves the web app, `/api/*` and `/mcp` on a single URL (the required test paths `/api/eval/token` and `/mcp` share a base URL). Recommended: **Render** (Docker web service) + **Neon** (PostgreSQL).

**Why not Render's free database or SQLite:** a Free Render Postgres database expires 30 days after creation (then is deleted after a 14-day grace period), and a Free Render web service loses its local files when it restarts, which would wipe SQLite. Use Neon, or a paid Render database.

### 1. Database (Neon)
Create a project at neon.com in the region nearest your Render region and copy the connection string (`postgresql://…?sslmode=require`).

### 2. Web service (Render)
1. Render → **New → Web Service** → pick this GitHub repo.
2. **Runtime:** Docker (the `Dockerfile` at the repo root). **Branch:** `main`. **Region:** near the database.
3. **Instance type:** Starter (always on) is recommended. Free spins down after 15 minutes idle, and waking takes about a minute, which can fail automated tests.
4. **Environment variables:**

   | Key | Value |
   |---|---|
   | `DATABASE_URL` | the Neon connection string |
   | `LLM_PROVIDER` | `gemini`, `groq`, `openrouter` or `openai` |
   | `LLM_API_KEY` | your key |
   | `LLM_MODEL` | a current tool-calling model name |
   | `CORS_ORIGINS` | `*` |
   | `EVAL_TOKEN_ENABLED` | `true` |

   Do not set `PORT`: Render provides it.
5. **Advanced → Health Check Path:** `/health`. Click **Create Web Service**. Tables and the dataset are created automatically on first start.
6. If you use the Free plan, add an UptimeRobot monitor on `https://<name>.onrender.com/health` every 5 minutes to keep it awake.

### 3. Verify
```bash
BASE=https://<name>.onrender.com
curl -s $BASE/health
curl -s -X POST $BASE/api/eval/token -H 'Content-Type: application/json' -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
curl -i -X POST $BASE/mcp -H 'Content-Type: application/json' -d '{}'      # 401
```
Then run the manual MCP checks above, open the URL in an incognito window and place an order through Genie.

### 4. Optional: web front end on Vercel
Vercel can serve the React app and proxy `/api`, `/mcp` and `/health` to Render. Create `frontend/vercel.json`:

```json
{
  "$schema": "https://openapi.vercel.sh/vercel.json",
  "rewrites": [
    { "source": "/api/:path*", "destination": "https://<name>.onrender.com/api/:path*" },
    { "source": "/mcp", "destination": "https://<name>.onrender.com/mcp" },
    { "source": "/health", "destination": "https://<name>.onrender.com/health" },
    { "source": "/(.*)", "destination": "/index.html" }
  ]
}
```
In Vercel: **Add New → Project** → this repo → **Root Directory** `frontend`, **Framework Preset** Vite, **Build Command** `npm run build`, **Output Directory** `dist`. Leave `VITE_API_URL` unset. Verify `/health`, `/api/eval/token`, `/mcp` and a chat message through the Vercel URL before using it as the live link; if anything differs, use the Render URL, which serves the full app by itself.

Health check: `GET /health`. Multiple instances are safe: MCP runs stateless, order status is a pure function of time, transitions are compare-and-set, and confirmations are claimed atomically in the database.

---

## Project layout

```
backend/src/           main.py (gateway), config, routes/, service/ (all rules), repository/, models/, schemas/,
                       middleware/, agent/ (Genie), database/, utils/ (geo, sanitizer, security)
backend/tests/         backend tests incl. a real MCP client over HTTP
mcp_server/twiggy_mcp/ server.py, tools/, prompts/, resources/, schemas.py, api_client.py
frontend/src/          pages/, components/, hooks/, context/, api/, styles/ (+ UI tests)
evals/                 run_evals.py, test_run_evals.py, results/
data/                  restaurants.json, dishes.json, intents.json (ids unchanged)
```

## Known limitations

- [Voice input and output use the browser's Web Speech API; tested in Chrome only / not tested. Edit to what you tried.]
- [The MCP server was tested with the official MCP Python client over HTTP, MCP Inspector, and Claude Desktop / Cursor. Edit to what you actually used.]
- Group orders and weather-based suggestions are not implemented.
- Payments, real restaurant acceptance, maps and geocoding are out of scope. ETA is `prep time + 3 min/km + 5 min`, from the user's coordinates (city centre by default).
- A cart from a restaurant in another city is allowed (so dataset ids always work) but carries a warning and a multi-hour ETA.
- Rate limiting is in memory, per instance.
- [On the Free hosting plan the first request after an idle period is slow. Remove if you use an always-on plan.]

## AI usage log

| Area | AI tool used | What it produced | What I did myself |
|---|---|---|---|
| Problem analysis and architecture | Claude | Layered design; "rules in code, not in the prompt" approach | [what you reviewed or decided] |
| Backend, MCP server, agent, frontend | Claude, [Antigravity / Cursor / other] | First version of the code | [what you read, ran, changed and debugged] |
| Tests and evals | Claude | Test suites and the eval script | [what you ran and found] |
| Dataset analysis | Claude | Allergen keys, closed restaurants, injected restaurants | [what you verified] |
| Bugs fixed | [tool] | [for example the Gemini `thought_signature` error] | [how you diagnosed it] |

[One sentence on how you made sure you understand every file.]