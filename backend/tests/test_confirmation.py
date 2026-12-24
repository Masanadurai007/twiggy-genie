from datetime import timedelta

from conftest import find_dish, make_user


def setup_cart(client, h, **kw):
    d = find_dish(client, no_allergens=True, max_price=250, **kw)
    assert client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=h).status_code == 200
    return d


def place(client, h, cid, **kw):
    return client.post("/api/orders", json={"confirmation_id": cid, **kw}, headers=h)


def code(r):
    return r.json()["error"]["code"]


def test_place_order_without_preview_is_rejected(client):
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    assert code(place(client, h, "cnf_DOESNOTEXIST")) == "confirmation_invalid"
    assert place(client, h, "").status_code == 422
    assert client.post("/api/orders", json={}, headers=h).status_code == 422
    assert client.get("/api/orders", headers=h).json()["orders"] == []


def test_valid_confirmation_places_exactly_one_order(client):
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    p = client.post("/api/orders/preview", headers=h).json()
    assert p["confirmation_id"].startswith("cnf_") and p["expires_in_seconds"] > 0
    r = place(client, h, p["confirmation_id"])
    assert r.status_code == 201 and r.json()["status"] == "PLACED"
    assert client.get("/api/cart", headers=h).json()["items"] == []      # cart cleared
    assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1


def test_confirmation_is_single_use(client):
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    assert place(client, h, cid).status_code == 201
    again = place(client, h, cid)
    assert again.status_code == 409 and code(again) == "confirmation_used"
    assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1


def test_expired_confirmation_is_rejected(client):
    from sqlalchemy import update
    from src.database.database import SessionLocal
    from src.models.models import Confirmation
    from src.utils.helper import utcnow
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    db = SessionLocal()
    db.execute(update(Confirmation).where(Confirmation.id == cid).values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit(); db.close()
    r = place(client, h, cid)
    assert r.status_code == 409 and code(r) == "confirmation_expired"
    assert client.get("/api/orders", headers=h).json()["orders"] == []


def test_confirmation_of_another_user_is_rejected(client):
    a, b = make_user(client, diet="nonveg"), make_user(client, diet="nonveg")
    setup_cart(client, a)
    setup_cart(client, b)
    cid_a = client.post("/api/orders/preview", headers=a).json()["confirmation_id"]
    r = place(client, b, cid_a)
    assert code(r) == "confirmation_invalid"                  # same answer as "does not exist": no id leakage
    assert client.get("/api/orders", headers=b).json()["orders"] == []
    assert place(client, a, cid_a).status_code == 201         # and it still works for its owner


def test_changing_the_cart_after_preview_invalidates_it(client):
    h = make_user(client, diet="nonveg")
    d = setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    client.post("/api/cart/items", json={"dish_id": d["id"], "quantity": 1}, headers=h)
    r = place(client, h, cid)
    assert r.status_code == 409 and code(r) == "cart_changed"


def test_changing_the_address_after_preview_invalidates_it(client):
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    client.put("/api/me", json={"address": "221B Baker Street"}, headers=h)
    assert code(place(client, h, cid)) == "cart_changed"


def test_new_preview_supersedes_the_old_one(client):
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    old = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    new = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    assert old != new
    assert code(place(client, h, old)) == "confirmation_superseded"
    assert place(client, h, new).status_code == 201


def test_closed_restaurant_blocks_placing_even_with_a_valid_confirmation(client):
    from sqlalchemy import update
    from src.database.database import SessionLocal
    from src.models.models import Restaurant
    h = make_user(client, diet="nonveg")
    d = setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    db = SessionLocal()
    db.execute(update(Restaurant).where(Restaurant.id == d["restaurant_id"]).values(is_open=False))
    db.commit()
    try:
        r = place(client, h, cid)
        assert r.status_code == 409 and code(r) == "restaurant_closed"
    finally:
        db.execute(update(Restaurant).where(Restaurant.id == d["restaurant_id"]).values(is_open=True))
        db.commit(); db.close()


def test_concurrent_placing_creates_exactly_one_order(client):
    import threading
    h = make_user(client, diet="nonveg")
    setup_cart(client, h)
    cid = client.post("/api/orders/preview", headers=h).json()["confirmation_id"]
    results = []

    def go():
        results.append(place(client, h, cid).status_code)

    ts = [threading.Thread(target=go) for _ in range(6)]
    [t.start() for t in ts]; [t.join() for t in ts]
    assert results.count(201) == 1
    assert len(client.get("/api/orders", headers=h).json()["orders"]) == 1
