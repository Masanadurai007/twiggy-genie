"""Genie's code-level rules, driven by a scripted LLM so behaviour is deterministic."""
import json

import pytest
from conftest import find_dish, make_user, sse
from src.agent.agent import GenieAgent
from src.agent.llm import LLMEvent
from src.routes import chat_routes


class Scripted:
    """Yields queued LLM responses: each is (text, [(tool, args)])."""
    model = "scripted"

    def __init__(self, *steps):
        self.steps, self.i = list(steps), 0

    async def stream(self, messages, tools):
        text, calls = self.steps[min(self.i, len(self.steps) - 1)]
        self.i += 1
        if text:
            yield LLMEvent("text", text)
        if calls:
            yield LLMEvent("tool_calls", [{"id": f"c{self.i}_{k}", "name": n, "arguments": json.dumps(a)}
                                          for k, (n, a) in enumerate(calls)])


@pytest.fixture
def scripted():
    def use(*steps):
        chat_routes.set_agent(GenieAgent(Scripted(*steps)))
    yield use
    chat_routes.set_agent(None)


def chat(client, h, msg, **kw):
    r = client.post("/api/chat", json={"message": msg, **kw}, headers=h)
    assert r.status_code == 200, r.text
    return sse(r)


def tools_of(events):
    return [(d["name"], d.get("blocked"), d.get("ok")) for t, d in events if t == "tool_result"]


def test_agent_cannot_place_an_order_in_the_same_turn_as_the_preview(client, scripted):
    h = make_user(client, diet="nonveg", allergens=[])
    d = find_dish(client, no_allergens=True, max_price=250)
    scripted(("", [("add_to_cart", {"dish_id": d["id"]})]), ("", [("preview_order", {})]),
             ("", [("place_order", {"confirmation_id": "will-be-replaced"})]), ("Preview ready", []))
    # the model guesses the id wrongly: blocked because it matches no previewed id
    ev = chat(client, h, "order the cheapest thing")
    assert ("place_order", True, False) in tools_of(ev)
    assert client.get("/api/orders", headers=h).json()["orders"] == []


def test_a_model_that_tries_to_place_right_after_preview_is_blocked(client, scripted):
    h = make_user(client, diet="nonveg", allergens=[])
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)

    class Eager(Scripted):
        async def stream(self, messages, tools):
            last = messages[-1]
            if last["role"] == "user":
                yield LLMEvent("tool_calls", [{"id": "p1", "name": "preview_order", "arguments": "{}"}])
            elif last["role"] == "tool" and "confirmation_id" in last["content"]:
                cid = json.loads(last["content"])["confirmation_id"]
                yield LLMEvent("tool_calls", [{"id": "p2", "name": "place_order",
                                               "arguments": json.dumps({"confirmation_id": cid})}])
            else:
                yield LLMEvent("text", "Waiting for your yes.")

    chat_routes.set_agent(GenieAgent(Eager()))
    try:
        ev = chat(client, h, "I want this")
    finally:
        chat_routes.set_agent(None)
    assert ("preview_order", False, True) in tools_of(ev) and ("place_order", True, False) in tools_of(ev)
    assert client.get("/api/orders", headers=h).json()["orders"] == []


class PlaceWhenAsked(Scripted):
    async def stream(self, messages, tools):
        last = messages[-1]
        if last["role"] == "user":
            cid = None
            for m in messages:
                if m["role"] == "tool" and "confirmation_id" in m["content"]:
                    cid = json.loads(m["content"])["confirmation_id"]
            if cid:
                yield LLMEvent("tool_calls", [{"id": f"pl{len(messages)}", "name": "place_order",
                                               "arguments": json.dumps({"confirmation_id": cid, "acknowledge": True})}])
            else:
                yield LLMEvent("tool_calls", [{"id": f"pv{len(messages)}", "name": "preview_order", "arguments": "{}"}])
        else:
            yield LLMEvent("text", "ok")


def test_only_an_explicit_yes_in_a_later_message_places_the_order(client):
    h = make_user(client, diet="nonveg", allergens=[])
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    chat_routes.set_agent(GenieAgent(PlaceWhenAsked()))
    try:
        chat(client, h, "show me the preview")                       # turn 1: preview shown
        ev = chat(client, h, "make it two")                          # turn 2: not a yes, model still tries
        assert ("place_order", True, False) in tools_of(ev)
        ev = chat(client, h, "yes but make it vegetarian")           # 'yes, but...' is not a plain yes
        assert ("place_order", True, False) in tools_of(ev)
        assert client.get("/api/orders", headers=h).json()["orders"] == []
        chat(client, h, "show me the preview again")                  # fresh preview (cart unchanged)
        ev = chat(client, h, "yes")                                   # now a plain yes
        assert ("place_order", False, True) in tools_of(ev), tools_of(ev)
        assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1
        assert any(t == "order" and d["order"]["status"] == "PLACED" for t, d in ev)
    finally:
        chat_routes.set_agent(None)


def test_acknowledge_flag_is_stripped_until_the_server_has_asked_and_the_user_agreed_again(client):
    h = make_user(client, diet="nonveg", allergens=[], budget=50)
    d = find_dish(client, no_allergens=True, min_price=100)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    chat_routes.set_agent(GenieAgent(PlaceWhenAsked()))
    try:
        chat(client, h, "preview please")
        ev = chat(client, h, "yes")             # model sends acknowledge=true immediately; code strips it
        res = [x for t, x in ev if t == "tool_result" and x["name"] == "place_order"][0]
        assert res["ok"] is False and res["error"]["error_code"] == "acknowledgement_required"
        assert client.get("/api/orders", headers=h).json()["orders"] == []
        ev = chat(client, h, "yes, go ahead")   # second, separate agreement -> acknowledge honoured
        assert ("place_order", False, True) in tools_of(ev)
    finally:
        chat_routes.set_agent(None)


def test_vague_and_empty_cart_requests_get_one_clarifying_question_without_calling_the_model(client, scripted):
    h = make_user(client, diet="veg", allergens=[])
    scripted(("SHOULD NOT BE USED", []))
    for msg in ("something nice", "make it two"):
        client.delete("/api/chat", headers=h)
        ev = chat(client, h, msg)
        text = "".join(d["text"] for t, d in ev if t == "token")
        assert text.endswith("?") and text.count("?") == 1 and "SHOULD NOT" not in text
        assert not [1 for t, _ in ev if t == "tool_call"]


def test_it_never_asks_twice_in_a_row(client, scripted):
    h = make_user(client, diet="veg", allergens=[])
    scripted(("Okay, searching.", []))
    ev1 = chat(client, h, "something nice")
    ev2 = chat(client, h, "anything good")
    assert "".join(d["text"] for t, d in ev1 if t == "token").endswith("?")
    assert "SHOULD" not in "".join(d["text"] for t, d in ev2 if t == "token")
    assert "Okay, searching." in "".join(d["text"] for t, d in ev2 if t == "token")


def test_hinglish_question_variant(client, scripted):
    h = make_user(client, diet="veg", allergens=[])
    ev = chat(client, h, "something nice", hinglish=True)
    assert "Zaroor" in "".join(d["text"] for t, d in ev if t == "token")


def test_conversation_history_persists_across_turns(client, scripted):
    h = make_user(client, diet="veg", allergens=[])
    scripted(("First reply.", []), ("Second reply.", []))
    chat(client, h, "hello there friend")
    chat(client, h, "and again")
    hist = client.get("/api/chat/history", headers=h).json()["messages"]
    assert [m["role"] for m in hist] == ["user", "assistant", "user", "assistant"]
    assert client.delete("/api/chat", headers=h).status_code == 204
    assert client.get("/api/chat/history", headers=h).json()["messages"] == []


def test_llm_outage_is_reported_without_changing_anything(client):
    from src.agent.llm import LLMUnavailable

    class Down:
        model = "down"

        async def stream(self, messages, tools):
            raise LLMUnavailable("provider down")
            yield

    h = make_user(client, diet="veg", allergens=[])
    chat_routes.set_agent(GenieAgent(Down()))
    try:
        ev = chat(client, h, "I want a veg biryani please")
    finally:
        chat_routes.set_agent(None)
    assert any(t == "error" and d["code"] == "llm_unavailable" for t, d in ev)
    assert ev[-1][0] == "done" and client.get("/api/cart", headers=h).json()["items"] == []


def test_chat_requires_auth(client):
    assert client.post("/api/chat", json={"message": "hi"}).status_code == 401
    assert client.post("/api/chat", json={"message": ""}, headers=make_user(client)).status_code == 422
