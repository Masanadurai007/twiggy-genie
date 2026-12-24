from conftest import make_user


def test_eval_token_contract(client):
    r = client.post("/api/eval/token", json={"diet": "veg", "allergens": ["peanut"], "city": "Chennai", "budget": 500})
    assert r.status_code == 200
    assert set(r.json()) == {"token"}
    h = {"Authorization": "Bearer " + r.json()["token"]}
    me = client.get("/api/me", headers=h).json()
    assert me["diet"] == "veg" and me["allergens"] == ["peanut"] and me["city"] == "Chennai" and me["budget"] == 500


def test_eval_token_creates_a_fresh_user_each_time(client):
    a = client.post("/api/eval/token", json={"diet": "jain"}).json()["token"]
    b = client.post("/api/eval/token", json={"diet": "jain"}).json()["token"]
    ha, hb = {"Authorization": "Bearer " + a}, {"Authorization": "Bearer " + b}
    assert client.get("/api/me", headers=ha).json()["id"] != client.get("/api/me", headers=hb).json()["id"]


def test_eval_token_accepts_all_diets_and_aliases(client):
    for diet in ["veg", "jain", "eggetarian", "nonveg", "vegetarian", "non-veg"]:
        assert client.post("/api/eval/token", json={"diet": diet, "city": "Bangalore"}).status_code == 200


def test_eval_token_rejects_bad_input(client):
    assert client.post("/api/eval/token", json={"diet": "carnivore"}).status_code == 422
    assert client.post("/api/eval/token", json={"city": "Atlantis"}).status_code == 422
    assert client.post("/api/eval/token", json={"budget": -5}).status_code == 422


def test_allergen_synonyms_are_normalised(client):
    h = make_user(client, allergens=["Peanuts", "tree nut", "prawn"])
    assert client.get("/api/me", headers=h).json()["allergens"] == ["peanut", "shellfish", "tree_nut"]


def test_signup_login_profile_roundtrip(client):
    r = client.post("/api/auth/signup", json={"email": "Asha@Example.com", "password": "correct horse",
                                              "diet": "jain", "allergens": ["soy"], "city": "Pune", "budget": 400,
                                              "address": "12 FC Road"})
    assert r.status_code == 201
    assert client.post("/api/auth/signup", json={"email": "asha@example.com", "password": "correct horse"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "asha@example.com", "password": "wrong password"}).status_code == 401
    tok = client.post("/api/auth/login", json={"email": "asha@example.com", "password": "correct horse"}).json()["token"]
    h = {"Authorization": "Bearer " + tok}
    me = client.get("/api/me", headers=h).json()
    assert me["diet"] == "jain" and me["address"] == "12 FC Road" and me["budget"] == 400
    upd = client.put("/api/me", json={"budget": 800, "allergens": ["dairy"]}, headers=h).json()
    assert upd["budget"] == 800 and upd["allergens"] == ["dairy"] and upd["diet"] == "jain"
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/me", headers=h).status_code == 401


def test_short_password_and_bad_email_rejected(client):
    assert client.post("/api/auth/signup", json={"email": "x@y.com", "password": "short"}).status_code == 422
    assert client.post("/api/auth/signup", json={"email": "not-an-email", "password": "longenough1"}).status_code == 422


def test_endpoints_need_a_valid_token(client):
    assert client.get("/api/cart").status_code == 401
    assert client.get("/api/cart", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert client.post("/api/orders/preview").status_code == 401


def test_users_cannot_see_each_others_cart_or_orders(client):
    from conftest import find_dish
    a, b = make_user(client, diet="nonveg"), make_user(client, diet="nonveg")
    d = find_dish(client, no_allergens=True, max_price=300)
    client.post("/api/cart/items", json={"dish_id": d["id"]}, headers=a)
    assert client.get("/api/cart", headers=b).json()["items"] == []
    pid = client.post("/api/orders/preview", headers=a).json()["confirmation_id"]
    order = client.post("/api/orders", json={"confirmation_id": pid}, headers=a).json()
    assert client.get(f"/api/orders/{order['order_id']}", headers=b).status_code == 404
    assert client.post(f"/api/orders/{order['order_id']}/cancel", headers=b).status_code == 404
    assert client.get(f"/api/orders/{order['order_id']}/events", headers=b).status_code == 404
    assert client.get("/api/orders", headers=b).json()["orders"] == []


def test_health_and_docs(client):
    assert client.get("/health").json() == {"status": "ok"}
    assert client.get("/api/openapi.json").status_code == 200


def test_unknown_routes_use_the_standard_error_shape(client):
    r = client.get("/api/does-not-exist")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"
    assert client.delete("/api/me").status_code == 405
