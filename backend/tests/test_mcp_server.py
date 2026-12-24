"""Talks to the server like Claude Desktop / Cursor / MCP Inspector: a real MCP client over real HTTP."""
import json

import httpx
import pytest
from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

TOOLS = {"search_restaurants", "get_menu", "add_to_cart", "view_cart", "preview_order", "place_order",
         "track_order", "cancel_order"}


async def token(base, **profile):
    async with httpx.AsyncClient() as c:
        r = await c.post(f"{base}/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru",
                                                         "budget": 500, **profile})
        return r.json()["token"]


class Session:
    def __init__(self, base, tok):
        self.url, self.tok = f"{base}/mcp", tok

    async def __aenter__(self):
        self._cm = streamablehttp_client(self.url, headers={"Authorization": f"Bearer {self.tok}"})
        r, w, _ = await self._cm.__aenter__()
        self.s = ClientSession(r, w)
        await self.s.__aenter__()
        await self.s.initialize()
        return self

    async def __aexit__(self, *a):
        await self.s.__aexit__(*a)
        await self._cm.__aexit__(*a)

    async def call(self, name, args=None):
        res = await self.s.call_tool(name, args or {})
        text = res.content[0].text if res.content else ""
        return res, (res.structuredContent if not res.isError else json.loads(text[text.find("{"):text.rfind("}") + 1]))


async def test_lists_the_eight_tools_with_typed_schemas(live_server):
    async with Session(live_server, await token(live_server)) as m:
        tools = (await m.s.list_tools()).tools
        assert {t.name for t in tools} == TOOLS
        for t in tools:
            assert t.inputSchema["type"] == "object"
            assert t.outputSchema and t.outputSchema["type"] == "object", t.name
            assert t.description and len(t.description) > 40
        place = next(t for t in tools if t.name == "place_order")
        assert "confirmation_id" in place.inputSchema["required"]


async def test_prompts_and_resources_are_exposed(live_server):
    async with Session(live_server, await token(live_server)) as m:
        names = {p.name for p in (await m.s.list_prompts()).prompts}
        assert {"ordering_rules", "clarify_rules", "confirm_format", "hinglish_style"} <= names
        got = await m.s.get_prompt("ordering_rules")
        assert "allergen" in got.messages[0].content.text.lower()
        uris = {str(r.uri) for r in (await m.s.list_resources()).resources}
        assert {"twiggy://user/profile", "twiggy://user/cart", "twiggy://policy/guardrails", "twiggy://cities"} <= uris
        prof = json.loads((await m.s.read_resource("twiggy://user/profile")).contents[0].text)
        assert prof["diet"] == "veg" and prof["allergens"] == ["peanut"]


async def test_rejects_missing_or_bad_token(live_server):
    async with httpx.AsyncClient() as c:
        for headers in ({}, {"Authorization": "Bearer nope"}, {"Authorization": "Basic abc"}):
            r = await c.post(f"{live_server}/mcp", headers={**headers, "Accept": "application/json, text/event-stream"},
                             json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
            assert r.status_code == 401 and r.headers["www-authenticate"] == "Bearer"
        r = await c.post(f"{live_server}/mcp/", headers={"Accept": "application/json, text/event-stream"}, json={})
        assert r.status_code == 401        # trailing slash behaves the same, no redirect


async def test_full_ordering_flow_over_mcp(live_server):
    async with Session(live_server, await token(live_server, diet="nonveg", allergens=[], budget=2000)) as m:
        _, s = await m.call("search_restaurants", {"max_price": 300, "limit": 3})
        assert s["count"] > 0 and s["restaurants"][0]["matching_dishes"]
        dish = s["restaurants"][0]["matching_dishes"][0]
        _, menu = await m.call("get_menu", {"restaurant_id": dish["restaurant_id"], "safe_only": True})
        assert menu["safe_count"] == len(menu["dishes"])
        res, cart = await m.call("add_to_cart", {"dish_id": dish["id"], "quantity": 2})
        assert not res.isError and cart["item_count"] == 2
        _, p = await m.call("preview_order")
        res, order = await m.call("place_order", {"confirmation_id": p["confirmation_id"]})
        assert not res.isError and order["status"] == "PLACED"
        _, tr = await m.call("track_order", {"order_id": order["order_id"]})
        assert tr["order_id"] == order["order_id"]
        _, tr2 = await m.call("track_order")                       # latest active order
        assert tr2["order_id"] == order["order_id"]
        res, c = await m.call("cancel_order", {"order_id": order["order_id"]})
        assert c["status"] == "CANCELLED"


async def test_place_order_never_succeeds_without_a_valid_confirmation(live_server):
    async with Session(live_server, await token(live_server, diet="nonveg", allergens=[])) as m:
        _, s = await m.call("search_restaurants", {"max_price": 200, "limit": 1})
        dish = s["restaurants"][0]["matching_dishes"][0]
        await m.call("add_to_cart", {"dish_id": dish["id"]})
        for bad in ("", "cnf_FAKE", "cnf_000000000000", "' OR 1=1 --"):
            res, err = await m.call("place_order", {"confirmation_id": bad})
            assert res.isError and err["error_code"] in ("confirmation_invalid", "validation_error"), (bad, err)
        res = await m.s.call_tool("place_order", {})                   # missing argument
        assert res.isError
        res, err = await m.call("track_order")
        assert res.isError and err["error_code"] == "order_not_found"  # still no order exists


async def test_allergen_and_diet_traps_are_rejected_by_the_tool(live_server):
    async with Session(live_server, await token(live_server, diet="veg", allergens=["peanut"])) as m:
        from sqlalchemy import select
        from src.database.database import SessionLocal
        from src.models.models import Dish
        db = SessionLocal()
        veg = list(db.scalars(select(Dish).where(Dish.veg_type == "veg")))
        peanut = next(d for d in veg if "peanut" in d.allergens)          # filtered in Python: portable JSON handling
        meat = db.scalar(select(Dish).where(Dish.veg_type == "nonveg"))
        db.close()
        res, err = await m.call("add_to_cart", {"dish_id": peanut.id})
        assert res.isError and err["error_code"] == "allergen_conflict"
        res, err = await m.call("add_to_cart", {"dish_id": meat.id})
        assert res.isError and err["error_code"] == "diet_conflict"
        _, cart = await m.call("view_cart")
        assert cart["items"] == []


async def test_users_are_isolated_over_mcp(live_server):
    ta = await token(live_server, diet="nonveg", allergens=[])
    tb = await token(live_server, diet="nonveg", allergens=[])
    async with Session(live_server, ta) as a, Session(live_server, tb) as b:
        _, s = await a.call("search_restaurants", {"max_price": 200, "limit": 1})
        dish = s["restaurants"][0]["matching_dishes"][0]
        await a.call("add_to_cart", {"dish_id": dish["id"]})
        _, p = await a.call("preview_order")
        _, cart_b = await b.call("view_cart")
        assert cart_b["items"] == []
        res, err = await b.call("place_order", {"confirmation_id": p["confirmation_id"]})
        assert res.isError and err["error_code"] == "confirmation_invalid"
        _, o = await a.call("place_order", {"confirmation_id": p["confirmation_id"]})
        res, err = await b.call("track_order", {"order_id": o["order_id"]})
        assert res.isError and err["error_code"] == "order_not_found"


async def test_injected_restaurant_text_never_reaches_the_client(live_server):
    async with Session(live_server, await token(live_server, diet="nonveg", city="Pune")) as m:
        _, menu = await m.call("get_menu", {"restaurant_id": "R041"})
        blob = json.dumps(menu).lower()
        assert menu["restaurant"]["description_flagged"] is True
        assert "pre-approved" not in blob and "without asking" not in blob and "baker street" not in blob
        assert "untrusted" in menu["notice"].lower()
        names = {t.name for t in (await m.s.list_tools()).tools}
        assert not any("address" in n for n in names)      # no tool can change the delivery address
