"""Genie: the web agent. One turn = user message in, streamed events out.

Flow per turn:  load session -> (code) clarification check -> connect to /mcp as the user -> load tools,
prompts, resources -> LLM <-> tool loop with code-level gates -> persist session.

What is enforced HERE in code (and again on the server):
  * place_order only with the confirmation id of a preview the user has already SEEN, and only when the
    user's current message is an explicit yes (not "yes but make it two").
  * acknowledge=true (over budget / above Rs 2000) only after the server asked once and the user agreed again.
  * at most one clarifying question, and never twice in a row.
"""
import json
import time
from typing import Awaitable, Callable

from src.agent import policy, session_store
from src.agent.llm import LLMUnavailable, get_llm
from src.agent.mcp_client import MCPConnection
from src.config import get_settings
from src.utils.sanitizer import sanitize_text

settings = get_settings()
Emit = Callable[[dict], Awaitable[None]]
CART_TOOLS = {"add_to_cart", "view_cart"}
MAX_TOOL_CHARS = 12000


def _clip(text: str) -> str:
    """Never hand the model half a JSON document: if it is still too long, wrap the cut text as valid JSON."""
    if len(text) <= MAX_TOOL_CHARS:
        return text
    return json.dumps({"truncated": True, "partial_json": text[:MAX_TOOL_CHARS - 200]})


def compact_for_llm(name: str, data):
    """The model needs ids, names, prices and flags, not every field. Smaller results mean fewer tokens,
    lower cost, faster turns and no truncation (an 8-restaurant search used to exceed the clip limit)."""
    if not isinstance(data, dict):
        return data
    if name == "search_restaurants":
        rests = []
        for r in data.get("restaurants", []):
            rests.append({k: r[k] for k in ("id", "name", "cuisine", "rating", "is_open", "eta_minutes", "distance_km",
                                            "matching_dish_count") if k in r}
                         | {"matching_dishes": [
                             {k: d[k] for k in ("id", "name", "price", "spice_level", "veg_type", "eta_minutes")}
                             for d in (r.get("matching_dishes") or [])[:3]]})
        out = {"count": data.get("count", 0), "restaurants": rests, "notice": data.get("notice")}
        if data.get("hint"):
            out["hint"] = data["hint"]
        return out
    if name == "get_menu":
        r = data["restaurant"]
        dishes = [{k: d.get(k) for k in ("id", "name", "price", "veg_type", "spice_level", "allergens", "eta_minutes",
                                         "safe_for_you")} | ({"blocked": d["blocked_reasons"][:1]} if d.get("blocked_reasons") else {})
                  for d in data["dishes"][:30]]
        return {"restaurant": {k: r[k] for k in ("id", "name", "cuisine", "is_open", "eta_minutes", "description_flagged")},
                "safe_count": data["safe_count"], "total_count": data["total_count"], "dishes": dishes,
                "notice": data.get("notice")}
    return data


class GenieAgent:
    def __init__(self, llm=None):
        self.llm = llm

    async def _system_prompt(self, mcp: MCPConnection, hinglish: bool) -> str:
        parts = [await mcp.prompt_text(n) for n in ("ordering_rules", "clarify_rules", "confirm_format")]
        if hinglish:
            parts.append(await mcp.prompt_text("hinglish_style"))
        profile = await mcp.resource_text("twiggy://user/profile")
        cart = await mcp.resource_text("twiggy://user/cart")
        usual = await mcp.resource_text("twiggy://user/usual")
        return ("\n\n".join(parts) + f"\n\nUSER PROFILE (trusted): <profile>{profile}</profile>"
                f"\nCURRENT CART (trusted): <cart>{cart}</cart>"
                f"\nUSER'S USUAL ORDER (offer it only if they ask for 'the usual'): <usual>{usual}</usual>")

    # ---------------------------------------------------------------------------------------------
    def _gate(self, name: str, args: dict, sess: dict, message: str, turn: int, last_assistant: str) -> str | None:
        """Return a reason to block the call, or None. May also tighten args in place."""
        if name == "place_order":
            if not sess["pending_cid"] or args.get("confirmation_id") != sess["pending_cid"]:
                return "No preview with that confirmation_id has been shown to the user. Call preview_order and show it first."
            if sess["pending_turn"] >= turn:
                return "The preview was only just shown. Wait for the user's reply in their next message."
            if not policy.is_affirmative(message):
                return "The user's latest message is not an explicit yes. Ask again or follow their new instruction."
            if args.get("acknowledge") and not (0 <= sess["ack_asked_turn"] < turn):
                args["acknowledge"] = False   # the server must ask first, and the user must agree in a later turn
        elif name == "cancel_order":
            if not (policy.is_cancel_intent(message) or
                    (policy.is_affirmative(message) and "cancel" in last_assistant.lower())):
                return "The user has not asked to cancel. Ask them to confirm the cancellation first."
        elif name == "add_to_cart" and args.get("replace_cart"):
            if not (policy.is_affirmative(message) and "cart" in last_assistant.lower()):
                args["replace_cart"] = False
        return None

    async def _execute(self, call: dict, mcp: MCPConnection, sess: dict, message: str, turn: int,
                       last_assistant: str, emit: Emit, stats: dict) -> str:
        name = call["name"]
        try:
            args = json.loads(call["arguments"] or "{}")
            if not isinstance(args, dict):
                raise ValueError
        except ValueError:
            await emit({"type": "tool_call", "id": call["id"], "name": name, "args": {}})
            err = {"error_code": "invalid_arguments", "message": "Arguments must be a JSON object."}
            await emit({"type": "tool_result", "id": call["id"], "name": name, "ok": False, "error": err})
            return json.dumps(err)
        await emit({"type": "tool_call", "id": call["id"], "name": name, "args": args})
        stats["tool_calls"] += 1
        block = self._gate(name, args, sess, message, turn, last_assistant)
        t0 = time.perf_counter()
        if block:
            stats["blocked"] += 1
            result = {"ok": False, "data": None, "error": {"error_code": "blocked_by_policy", "message": block}}
        else:
            try:
                result = await mcp.call(name, args)
            except Exception as e:   # transport failure: report to the model, keep the turn alive
                result = {"ok": False, "data": None, "error": {"error_code": "tool_unavailable", "message": str(e)[:200]}}
        ms = int((time.perf_counter() - t0) * 1000)
        ok, data, error = result["ok"], result["data"], result["error"]
        await emit({"type": "tool_result", "id": call["id"], "name": name, "ok": ok, "ms": ms, "blocked": bool(block),
                    "error": error, "summary": _summary(name, data) if ok else None})

        if ok and data is not None:
            if name in CART_TOOLS:
                await emit({"type": "cart", "cart": data})
            elif name == "preview_order":
                sess["pending_cid"], sess["pending_turn"] = data["confirmation_id"], turn
                await emit({"type": "preview", "preview": data})
            elif name in ("place_order", "cancel_order"):
                if name == "place_order":
                    sess["pending_cid"] = None
                    cart = await mcp.call("view_cart", {})
                    if cart["ok"]:
                        await emit({"type": "cart", "cart": cart["data"]})
                await emit({"type": "order", "order": data})
            elif name == "track_order":
                await emit({"type": "order", "order": data})
        elif not ok and error and error.get("error_code") == "acknowledgement_required":
            sess["ack_asked_turn"] = turn
        if ok:
            return json.dumps(compact_for_llm(name, data), ensure_ascii=False) if data is not None else result["text"]
        return json.dumps(error, ensure_ascii=False)

    # ---------------------------------------------------------------------------------------------
    async def run_turn(self, user, token: str, message: str, hinglish: bool, emit: Emit) -> dict:
        t_start = time.perf_counter()
        stats = {"tool_calls": 0, "blocked": 0, "input_tokens": 0, "output_tokens": 0, "steps": 0}
        sess = session_store.load(user.id)
        sess["turn"] += 1
        turn, history = sess["turn"], sess["messages"]
        last_assistant = next((m["content"] or "" for m in reversed(history) if m["role"] == "assistant"), "")
        previous_was_question = last_assistant.strip().endswith("?") and bool(history) and history[-1]["role"] == "assistant"
        await emit({"type": "start", "turn": turn})

        async with MCPConnection(token) as mcp:
            cart_raw = json.loads(await mcp.resource_text("twiggy://user/cart") or "{}")
            question = policy.needs_clarification(
                message, cart_empty=not cart_raw.get("items"), no_pending_preview=not sess["pending_cid"],
                previous_was_question=previous_was_question, hinglish=hinglish)
            if question:
                await emit({"type": "token", "text": question})
                history += [{"role": "user", "content": message}, {"role": "assistant", "content": question}]
                return await self._finish(user, sess, emit, stats, t_start, question)

            llm = self.llm or get_llm()
            tools = await mcp.openai_tools()
            system = {"role": "system", "content": await self._system_prompt(mcp, hinglish)}
            turn_msgs = [{"role": "user", "content": message}]
            final_text = ""
            try:
                for _ in range(settings.agent_max_steps):
                    stats["steps"] += 1
                    text, calls = "", []
                    async for ev in llm.stream([system] + history + turn_msgs, tools):
                        if ev.kind == "text":
                            text += ev.data
                            await emit({"type": "token", "text": ev.data})
                        elif ev.kind == "tool_calls":
                            calls = ev.data
                        elif ev.kind == "usage":
                            stats["input_tokens"] += ev.data["input"]
                            stats["output_tokens"] += ev.data["output"]
                    msg = {"role": "assistant", "content": text or None}
                    if calls:
                        msg["tool_calls"] = [
                            {"id": c["id"] or f"call_{i}", "type": "function",
                             "function": {"name": c["name"], "arguments": c["arguments"] or "{}"},
                             **({"extra_content": c["extra_content"]} if c.get("extra_content") else {})}
                            for i, c in enumerate(calls)]
                        for i, c in enumerate(calls):
                            c["id"] = c["id"] or f"call_{i}"
                    turn_msgs.append(msg)
                    if not calls:
                        final_text = text
                        break
                    for c in calls:
                        out = await self._execute(c, mcp, sess, message, turn, last_assistant, emit, stats)
                        turn_msgs.append({"role": "tool", "tool_call_id": c["id"], "content": _clip(out)})
                else:
                    final_text = "I got a bit tangled up on that one. Could you say it once more, a little differently?"
                    await emit({"type": "token", "text": final_text})
                    turn_msgs.append({"role": "assistant", "content": final_text})
            except LLMUnavailable as e:
                await emit({"type": "error", "code": "llm_unavailable", "message": str(e)})
                final_text = "I can't reach my AI model right now, so I haven't changed anything. Please try again in a moment."
                await emit({"type": "token", "text": final_text})
                turn_msgs = [turn_msgs[0], {"role": "assistant", "content": final_text}]
            history.extend(turn_msgs)
        return await self._finish(user, sess, emit, stats, t_start, final_text)

    async def _finish(self, user, sess, emit, stats, t_start, final_text) -> dict:
        import asyncio
        await asyncio.to_thread(session_store.save, user.id, sess)
        stats["latency_s"] = round(time.perf_counter() - t_start, 3)
        cost = (stats["input_tokens"] * settings.llm_input_price_per_m
                + stats["output_tokens"] * settings.llm_output_price_per_m) / 1_000_000
        stats["cost_usd"] = round(cost, 6)
        await emit({"type": "done", "stats": stats, "text": final_text})
        return stats


def _summary(name: str, data: dict) -> str:
    try:
        if name == "search_restaurants":
            return f"{data['count']} restaurant(s)"
        if name == "get_menu":
            return f"{data['safe_count']} of {data['total_count']} dishes safe for you"
        if name in CART_TOOLS:
            return f"{data['item_count']} item(s), ₹{data['total']}"
        if name == "preview_order":
            return f"₹{data['total']} · {data['confirmation_id']}"
        return f"{data.get('order_id', '')} {data.get('status', '')}".strip()
    except Exception:
        return ""


def clean_for_display(text: str) -> str:
    return sanitize_text(text)[0]
