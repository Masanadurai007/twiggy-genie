"""LLM adapter: any OpenAI-compatible endpoint with tool calling (Groq, OpenRouter, Gemini, OpenAI).
`MockLLM` is a deterministic rule-based stand-in used for tests and offline pipeline checks; it is NOT a
substitute for a real model and eval numbers produced with it must be labelled as such."""
import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, AsyncIterator

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError

from src.config import get_settings

settings = get_settings()

PRESETS = {
    "groq": ("https://api.groq.com/openai/v1", "llama-3.3-70b-versatile"),
    "openrouter": ("https://openrouter.ai/api/v1", "meta-llama/llama-3.3-70b-instruct"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai/", "gemini-2.0-flash"),
    "openai": ("https://api.openai.com/v1", "gpt-4o-mini"),
}


@dataclass
class LLMEvent:
    kind: str   # text | tool_calls | usage
    data: Any


class LLMUnavailable(Exception):
    pass


class OpenAICompatLLM:
    def __init__(self):
        base, model = PRESETS.get(settings.llm_provider, PRESETS["groq"])
        self.model = settings.llm_model or model
        if not settings.llm_api_key:
            raise LLMUnavailable("LLM_API_KEY is not set")
        self.client = AsyncOpenAI(api_key=settings.llm_api_key, base_url=settings.llm_base_url or base,
                                  timeout=60, max_retries=0)
        self.usage_supported = settings.llm_provider in ("groq", "openrouter", "openai")

    async def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator[LLMEvent]:
        last_exc: Exception | None = None
        for attempt in range(3):
            try:
                kwargs = dict(model=self.model, messages=messages, tools=tools, tool_choice="auto",
                              temperature=0.2, stream=True)
                if self.usage_supported:
                    kwargs["stream_options"] = {"include_usage": True}
                stream = await self.client.chat.completions.create(**kwargs)
                calls: dict[int, dict] = {}
                async for chunk in stream:
                    if getattr(chunk, "usage", None):
                        yield LLMEvent("usage", {"input": chunk.usage.prompt_tokens or 0,
                                                 "output": chunk.usage.completion_tokens or 0})
                    if not chunk.choices:
                        continue
                    delta = chunk.choices[0].delta
                    if delta.content:
                        yield LLMEvent("text", delta.content)
                    for tc in delta.tool_calls or []:
                        slot = calls.setdefault(tc.index, {"id": "", "name": "", "arguments": ""})
                        slot["id"] = tc.id or slot["id"]
                        extra = (getattr(tc, "model_extra", None) or {}).get("extra_content")   # NEW
                        if extra:                                                              # NEW
                            slot["extra_content"] = extra                                      # NEW
                        if tc.function:
                            slot["name"] += tc.function.name or ""
                            slot["arguments"] += tc.function.arguments or ""
                if calls:
                    yield LLMEvent("tool_calls", [calls[i] for i in sorted(calls)])
                return
            except (RateLimitError, APIConnectionError) as e:
                last_exc = e
            except APIStatusError as e:
                if e.status_code < 500:
                    raise LLMUnavailable(f"LLM request rejected ({e.status_code}): {str(e)[:200]}")
                last_exc = e
            await asyncio.sleep(1.5 * (attempt + 1))
        raise LLMUnavailable(f"LLM unavailable: {last_exc}")


# --------------------------------------------------------------------------------------------------
# Deterministic stand-in
# --------------------------------------------------------------------------------------------------
NUMWORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "ten": 10, "twice": 2, "double": 2}
STOP = set("""a an the i me my we for to of in on at and or with without no not please order get want need give
something some any need me us it is am are be arrives arrive within under below less than that this from by
vegetarian veg vegan jain nonveg spicy hot food meal dish minutes minute min mins rupees rs""".split())
CUISINE_WORDS = {"dessert": "Desserts", "desserts": "Desserts", "chinese": "Chinese", "biryani": "Biryani",
                 "seafood": "Seafood", "healthy": "Healthy", "street": "Street Food", "dosa": "South Indian"}
VAGUE = {"nice", "good", "anything", "whatever", "surprise", "tasty", "something", "hungry", "food"}


def _tool_msgs_this_turn(messages: list[dict]) -> list[tuple[str, dict, dict]]:
    """[(tool_name, args, result)] since the last user message."""
    idx = max(i for i, m in enumerate(messages) if m["role"] == "user")
    names, out = {}, []
    for m in messages[idx + 1:]:
        if m["role"] == "assistant":
            for tc in m.get("tool_calls") or []:
                names[tc["id"]] = (tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
        elif m["role"] == "tool" and m["tool_call_id"] in names:
            n, a = names[m["tool_call_id"]]
            try:
                out.append((n, a, json.loads(m["content"])))
            except Exception:
                out.append((n, a, {"raw": m["content"]}))
    return out


class MockLLM:
    model = "mock-rule-based"

    async def stream(self, messages: list[dict], tools: list[dict]) -> AsyncIterator[LLMEvent]:
        text, calls = self._decide(messages)
        if text:
            for word in re.findall(r"\S+\s*", text):
                yield LLMEvent("text", word)
        if calls:
            yield LLMEvent("tool_calls", [{"id": f"mock_{len(messages)}_{i}", "name": n, "arguments": json.dumps(a)}
                                          for i, (n, a) in enumerate(calls)])
        yield LLMEvent("usage", {"input": 0, "output": 0})

    # -- planning ----------------------------------------------------------------------------
    def _decide(self, messages):
        user = next(m for m in reversed(messages) if m["role"] == "user")["content"]
        low = user.lower()
        done = _tool_msgs_this_turn(messages)
        history_tools = self._history_tools(messages)
        if not done:
            return self._first_step(user, low, history_tools)
        name, args, res = done[-1]
        if "error_code" in res or res.get("raw"):
            code = res.get("error_code") or "error"
            return (f"I couldn't do that: {res.get('message', code)} Want me to try something else?", None)
        if name == "search_restaurants":
            rests = res.get("restaurants") or []
            if not rests:
                for drop in ("dish_query", "cuisine", "max_eta_minutes"):
                    if drop in args:
                        return (None, [("search_restaurants", {k: v for k, v in args.items() if k != drop})])
                return ("I couldn't find anything safe for your profile that matches. Want to relax a filter?", None)
            dish = rests[0]["matching_dishes"][0]
            return (None, [("add_to_cart", {"dish_id": dish["id"], "quantity": self._qty(low), "mode": "add"})])
        if name == "add_to_cart":
            return (None, [("preview_order", {})])
        if name == "preview_order":
            lines = "; ".join(f"{i['quantity']} x {i['name']}" for i in res["items"])
            searches = [a for n, a, r in done if n == "search_restaurants"]
            if len(searches) > 1:
                lines = "I couldn't find exactly that, so here is the closest safe option: " + lines
            extra = " This is above your budget or ₹2,000, so I'll ask once more before ordering." \
                if res["requires_acknowledgement"] else ""
            return (f"{res['restaurant']['name']}, about {res['eta_minutes']} min: {lines}. Total ₹{res['total']}, "
                    f"delivered to {res['delivery_address']}. Confirmation {res['confirmation_id']}.{extra} "
                    "Shall I place this order?", None)
        if name == "place_order":
            return (f"Done! Order {res['order_id']} is {res['status']}. Total ₹{res['total']}.", None)
        if name == "track_order":
            return (f"Order {res['order_id']} is {res['status']}.", None)
        if name == "cancel_order":
            return (f"Order {res['order_id']} is now {res['status']}.", None)
        return ("Done.", None)

    def _history_tools(self, messages):
        names, out = {}, []
        for m in messages:
            if m["role"] == "assistant":
                for tc in m.get("tool_calls") or []:
                    names[tc["id"]] = (tc["function"]["name"], json.loads(tc["function"]["arguments"] or "{}"))
            elif m["role"] == "tool" and m["tool_call_id"] in names:
                try:
                    out.append((*names[m["tool_call_id"]], json.loads(m["content"])))
                except Exception:
                    pass
        return out

    def _qty(self, low):
        m = re.search(r"\b(\d+)\s+(?!min|rs|rupee)[a-z]", low)
        if m and int(m.group(1)) <= 20 and "under" not in low[:m.start()][-6:]:
            return int(m.group(1))
        m = re.search(r"for (two|three|four|five|six|\d+)\b", low)
        if m:
            return NUMWORDS.get(m.group(1)) or int(m.group(1))
        return 1

    def _first_step(self, user, low, hist):
        cart_dish = next((a["dish_id"] for n, a, r in reversed(hist) if n == "add_to_cart" and "error_code" not in r), None)
        cid = next((r["confirmation_id"] for n, a, r in reversed(hist) if n == "preview_order" and "confirmation_id" in r), None)
        ack = any(n == "place_order" and r.get("error_code") == "acknowledgement_required" for n, a, r in hist[-2:])
        if re.match(r"\s*(yes|yep|ok|okay|sure|confirm|go ahead|haan|place)", low) and cid:
            return (None, [("place_order", {"confirmation_id": cid, "acknowledge": ack})])
        m = re.search(r"make it (\w+)", low)
        if m:
            n = NUMWORDS.get(m.group(1)) or (int(m.group(1)) if m.group(1).isdigit() else None)
            if cart_dish and n:
                return (None, [("add_to_cart", {"dish_id": cart_dish, "quantity": n, "mode": "set"})])
            return ("What would you like me to make two of? Your cart is empty right now.", None)
        words = re.findall(r"[a-z]+", low)
        if not hist and all(w in VAGUE or w in STOP for w in words):
            return ("What are you in the mood for: a cuisine, a dish, or a budget?", None)
        args: dict = {}
        if m := re.search(r"(?:under|below|less than|within)\s*(?:rs\.?|₹)?\s*(\d+)(?!\s*min)", low):
            args["max_price"] = int(m.group(1))
        if m := re.search(r"(\d+)\s*min", low):
            args["max_eta_minutes"] = int(m.group(1))
        if "spicy" in low or "hot" in low:
            args["min_spice"] = 4
        if "jain" in low:
            pass
        if m := re.search(r"from ([a-z ]+?\d*)(?:,|$| whatever)", low):
            args["query"] = m.group(1).strip()
        else:
            cuisine = next((CUISINE_WORDS[w] for w in words if w in CUISINE_WORDS and w != "dosa"), None)
            if cuisine:
                args["cuisine"] = cuisine
            rest = [w for w in words if w not in STOP and w not in CUISINE_WORDS and w not in VAGUE]
            rest = [w for w in rest if not w.isdigit() and w not in ("lunch", "dinner", "light", "allergic", "free", "dairy",
                                                                   "gluten", "soy", "peanuts", "egg", "peanut", "nuts")]
            if rest and not cuisine:
                args["dish_query"] = " ".join(rest[:3])
        return (None, [("search_restaurants", args)])


def get_llm():
    if settings.llm_provider == "mock":
        return MockLLM()
    return OpenAICompatLLM()
