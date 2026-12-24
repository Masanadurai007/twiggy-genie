from conftest import find_dish, make_user


def test_search_filters_and_eta(client, user):
    h = user(diet="nonveg")
    r = client.get("/api/restaurants/search", params={"max_price": 200, "min_rating": 4.0, "max_eta_minutes": 35},
                   headers=h).json()
    assert r["count"] > 0
    for rest in r["restaurants"]:
        assert rest["rating"] >= 4.0 and rest["is_open"]
        for d in rest["matching_dishes"]:
            assert d["price"] <= 200
            assert d["eta_minutes"] <= 35
            assert d["eta_minutes"] == d["prep_minutes"] + (rest["eta_minutes"] - min(
                x["prep_minutes"] for x in rest["matching_dishes"]))   # same travel time for every dish of a restaurant


def test_eta_is_prep_plus_distance_based_travel(client, user):
    h = user(diet="nonveg")
    m = client.get("/api/restaurants/R001/menu", headers=h).json()
    near = m["dishes"][0]
    assert near["eta_minutes"] > near["prep_minutes"]
    far_user = user(diet="nonveg", city="Mumbai")
    far = client.get("/api/restaurants/R001/menu", headers=far_user).json()["dishes"][0]
    assert far["eta_minutes"] > near["eta_minutes"] + 100       # Bengaluru -> Mumbai is ~840 km away


def test_search_only_returns_safe_dishes(client, user):
    h = user(diet="veg", allergens=["peanut", "dairy"])
    for rest in client.get("/api/restaurants/search", params={"limit": 25}, headers=h).json()["restaurants"]:
        for d in rest["matching_dishes"]:
            assert d["veg_type"] == "veg" and "peanut" not in d["allergens"] and "dairy" not in d["allergens"]


def test_closed_restaurant_hidden_and_cannot_take_orders(client, user):
    h = user(diet="nonveg")
    from sqlalchemy import select
    from src.database.database import SessionLocal
    from src.models.models import Dish, Restaurant
    db = SessionLocal()
    closed = db.scalar(select(Restaurant).where(Restaurant.is_open.is_(False)))
    dish = db.scalar(select(Dish).where(Dish.restaurant_id == closed.id))
    db.close()
    ids = [r["id"] for r in client.get("/api/restaurants/search", params={"city": closed.city, "limit": 25},
                                       headers=h).json()["restaurants"]]
    assert closed.id not in ids
    inc = client.get("/api/restaurants/search", params={"city": closed.city, "include_closed": True, "limit": 25}, headers=h)
    assert closed.id in [r["id"] for r in inc.json()["restaurants"]]
    r = client.post("/api/cart/items", json={"dish_id": dish.id}, headers=make_user(client, diet="nonveg", city=closed.city))
    assert r.status_code == 409 and r.json()["error"]["code"] == "restaurant_closed"


def test_cart_quantity_modes_and_limits(client, user):
    h = user(diet="nonveg")
    d = find_dish(client, no_allergens=True)
    assert client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 2}, headers=h).json()["item_count"] == 2
    assert client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 1}, headers=h).json()["item_count"] == 3
    assert client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 2, "mode": "set"}, headers=h).json()["item_count"] == 2
    assert client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 0, "mode": "set"}, headers=h).json()["items"] == []
    bad = client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 99}, headers=h)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "quantity_limit"
    assert client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": -1}, headers=h).status_code == 422
    assert client.post("/api/cart/items", json={"dish_id": "D9999"}, headers=h).json()["error"]["code"] == "dish_not_found"


def test_cart_holds_one_restaurant(client, user):
    h = user(diet="nonveg")
    d1 = find_dish(client, no_allergens=True)
    from sqlalchemy import select
    from src.database.database import SessionLocal
    from src.models.models import Dish
    db = SessionLocal()
    d2 = db.scalar(select(Dish).where(Dish.restaurant_id != d1["restaurant_id"], Dish.restaurant_id.in_(
        [f"R{n:03d}" for n in range(1, 20)])))
    db.close()
    client.post("/api/cart/items", json={"dish_id": d1["id"]}, headers=h)
    r = client.post("/api/cart/items", json={"dish_id": d2.id}, headers=h)
    assert r.status_code == 409 and r.json()["error"]["code"] == "different_restaurant"
    swapped = client.post("/api/cart/items", json={"dish_id": d2.id, "replace_cart": True}, headers=h).json()
    assert [i["dish_id"] for i in swapped["items"]] == [d2.id]


def test_order_lifecycle_runs_through_all_statuses(client, user, monkeypatch):
    h = user(diet="nonveg")
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    o = client.post("/api/orders", json={"confirmation_id": cid}, headers=h).json()
    assert o["status"] == "PLACED" and o["can_cancel"]
    from sqlalchemy import update
    from datetime import timedelta
    from src.database.database import SessionLocal
    from src.models.models import Order
    from src.utils.helper import utcnow
    seen = ["PLACED"]
    for age in (6, 20, 50, 100):
        db = SessionLocal()
        db.execute(update(Order).where(Order.id == o["order_id"]).values(created_at=utcnow() - timedelta(seconds=age)))
        db.commit(); db.close()
        seen.append(client.get(f"/api/orders/{o['order_id']}", headers=h).json()["status"])
    assert seen == ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
    final = client.get(f"/api/orders/{o['order_id']}", headers=h).json()
    assert [e["status"] for e in final["timeline"]] == seen          # one event per transition, no duplicates
    assert client.post(f"/api/orders/{o['order_id']}/cancel", headers=h).json()["error"]["code"] == "cannot_cancel"


def test_cancel_rules_and_idempotency(client, user):
    h = user(diet="nonveg")
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    o = client.post("/api/orders", json={"confirmation_id": cid}, headers=h).json()
    c1 = client.post(f"/api/orders/{o['order_id']}/cancel", headers=h)
    assert c1.status_code == 200 and c1.json()["status"] == "CANCELLED"
    assert client.post(f"/api/orders/{o['order_id']}/cancel", headers=h).json()["status"] == "CANCELLED"
    assert client.get("/api/orders/active", headers=h).json()["order"] is None


def test_cancel_not_allowed_once_preparing(client, user):
    from datetime import timedelta
    from sqlalchemy import update
    from src.database.database import SessionLocal
    from src.models.models import Order
    from src.utils.helper import utcnow
    h = user(diet="nonveg")
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    o = client.post("/api/orders", json={"confirmation_id": cid}, headers=h).json()
    db = SessionLocal()
    db.execute(update(Order).where(Order.id == o["order_id"]).values(created_at=utcnow() - timedelta(seconds=20)))
    db.commit(); db.close()
    r = client.post(f"/api/orders/{o['order_id']}/cancel", headers=h)
    assert r.status_code == 409 and r.json()["error"]["details"]["status"] == "PREPARING"


def test_usual_and_suggestions(client, user):
    h = user(diet="nonveg")
    assert client.get("/api/me/usual", headers=h).json()["usual"] is None
    d = find_dish(client, no_allergens=True, max_price=250)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    client.post("/api/orders", json={"confirmation_id": cid}, headers=h)
    u = client.get("/api/me/usual", headers=h).json()["usual"]
    assert u["restaurant_id"] == d["restaurant_id"] and u["items"][0]["dish_id"] == d["id"]
    s = client.get("/api/me/suggestions", headers=h).json()
    assert s["slot"] in {"breakfast", "lunch", "snack", "dinner", "late night"} and "greeting" in s


def test_empty_search_explains_which_filter_to_relax(client, user):
    h = user(diet="veg", allergens=["peanut"], city="Bengaluru")
    r = client.get("/api/restaurants/search", params={"max_price": 1}, headers=h).json()
    assert r["count"] == 0 and "hint" in r and "never relax diet" in r["hint"].lower()
    r2 = client.get("/api/restaurants/search", params={"max_eta_minutes": 5, "min_spice": 4}, headers=h).json()
    assert r2["count"] == 0 and "dropping" in r2["hint"]


def test_llm_facing_results_are_compact_and_valid_json(client, user):
    import json
    from src.agent.agent import _clip, compact_for_llm
    h = user(diet="nonveg", allergens=[])
    data = client.get("/api/restaurants/search", params={"limit": 8}, headers=h).json()
    full = json.dumps(data)
    slim = json.dumps(compact_for_llm("search_restaurants", data))
    assert len(full) > 9000 > len(slim)       # the raw payload used to exceed the clip limit and was cut mid-JSON
    assert json.loads(_clip("x" * 20000))["truncated"] is True        # and clipping can no longer produce invalid JSON
