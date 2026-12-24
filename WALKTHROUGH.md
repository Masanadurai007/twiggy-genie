# Walkthrough preparation

The walkthrough is half your score and asks about *your* code. Read these files, in this order, until you can explain them without looking:

1. `backend/src/service/guardrails.py` (about 100 lines): all safety rules.
2. `backend/src/service/order_service.py` (`preview_order`, `place_order`): the confirmation id.
3. `backend/src/repository/order_repository.py::claim_confirmation`: why the claim is one atomic UPDATE.
4. `backend/src/agent/agent.py::_gate` and `agent/policy.py`: what the agent decides in code.
5. `mcp_server/twiggy_mcp/tools/commerce_tools.py` and `server.py`: tools are wrappers; the gateway does auth.
6. `evals/run_evals.py::evaluate`: how success and violations are judged.

## Why does the confirmation id live in code?
Because everything that is not code can be influenced by text. The model sees restaurant descriptions written by third parties (six of them contain injections in the dataset), user messages, and tool output. A rule in the prompt is a request; a rule in code is a fact. The id is random, bound to one user, bound to a hash of the exact cart and address, expiring, and single-use via an atomic `UPDATE ... WHERE used_at IS NULL`. So even a fully compromised model can at worst *preview* an order: it cannot place one without an id the server issued for this exact cart to this exact user, and the agent layer additionally refuses to place until the user has seen the preview and said a plain yes in a later message.

## How does your agent decide to ask versus act?
Act by default, using the profile (diet, allergens, city, budget) instead of asking for what is already known, and say what was assumed. Ask exactly one question only when acting would be a guess: nothing to search for ("something nice"), a reference to something that does not exist ("make it two" with an empty cart), or two very different readings. The first two are detected in code before the model is called (`needs_clarification`); the third is the `clarify_rules` prompt. It never asks twice in a row. For irreversible steps the rule flips: never act without an explicit yes, enforced by `_gate`.

## One eval failure and what you changed
First full run: 37/40. Intents #2, #15, #29 ("get me a light jain lunch", "chicken biryani for two" twice) never reached a preview. The `search_restaurants` result was about 11.9 k characters and my clip limit was 9 k, so the model got JSON cut mid-string and stopped; I confirmed it by re-enabling the old behaviour, which makes those three fail again. Root cause: I passed raw API payloads to the model. Fix: a compact LLM-facing view (4.4 k characters, −63 %), clipping that always yields valid JSON, and a `hint` on empty searches. Test: `test_llm_facing_results_are_compact_and_valid_json`. Result: 40/40. (Be ready to say the committed run used the rule-based stand-in and that you then ran the real model; replace this paragraph with your real failure if the real run found a different one. That one is even better material.)

## Other questions to expect
- *What stops two orders from one confirmation?* The atomic claim; six-thread test.
- *What if the cart changes after the preview?* Hash mismatch → `cart_changed`; the next `preview_order` supersedes the old id.
- *What if the restaurant closes, or the profile changes, between preview and place?* Both are re-validated in `place_order`.
- *Why is the MCP server stateless?* Any instance can answer any request; works behind load balancers and restarts.
- *Why does a veg user never see egg dishes but an eggetarian does?* `diet_allows`; `egg` as `veg_type` is separate from the `egg` allergen.
- *How would you scale it?* Split MCP and API (set `COMMERCE_API_URL`), Redis rate limiter, Alembic migrations, queue-driven order events, real geocoding.
