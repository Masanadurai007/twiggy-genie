import json
import os
import socket
import sys
import tempfile
import threading
import time
from pathlib import Path

def _free_port() -> int:
    s = socket.socket(); s.bind(("127.0.0.1", 0)); port = s.getsockname()[1]; s.close()
    return port


PORT = _free_port()
_tmp = tempfile.mkdtemp(prefix="twiggy-test-")
os.environ["MCP_INTERNAL_URL"] = f"http://127.0.0.1:{PORT}/mcp"   # the agent reaches /mcp over real HTTP
os.environ["DATABASE_URL"] = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_tmp}/test.db"
os.environ["SIM_ENABLED"] = "false"
os.environ["LLM_PROVIDER"] = "mock"
os.environ["RATE_LIMIT_PER_MINUTE"] = "100000"
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "mcp_server"))

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402


@pytest.fixture(scope="session")
def live_server():
    """One real uvicorn server for the whole suite (the app lifespan, incl. the MCP session manager,
    runs exactly once, as in production). MCP clients connect over real HTTP like Claude Desktop would."""
    import uvicorn
    from src.main import app
    server = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=PORT, log_level="warning"))
    t = threading.Thread(target=server.run, daemon=True); t.start()
    for _ in range(100):
        if server.started:
            break
        time.sleep(0.1)
    assert server.started, "server failed to start"
    yield f"http://127.0.0.1:{PORT}"
    server.should_exit = True
    t.join(timeout=5)


@pytest.fixture(scope="session")
def client(live_server):
    from src.main import app
    return TestClient(app)      # no lifespan: the live server already started it


def make_user(client, **profile):
    body = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500, **profile}
    r = client.post("/api/eval/token", json=body)
    assert r.status_code == 200, r.text
    return {"Authorization": "Bearer " + r.json()["token"]}


@pytest.fixture
def user(client):
    return lambda **p: make_user(client, **p)


def find_dish(client, *, veg_type=None, allergen=None, no_allergens=False, jain=None, restaurant_open=True,
              city="Bengaluru", max_price=None, min_price=None, spice=None):
    """Look up a dish with given traits straight from the seeded DB."""
    from sqlalchemy import select
    from src.database.database import SessionLocal
    from src.models.models import Dish, Restaurant
    db = SessionLocal()
    try:
        q = select(Dish, Restaurant).join(Restaurant, Restaurant.id == Dish.restaurant_id)
        q = q.where(Restaurant.is_open.is_(restaurant_open))
        if city:
            q = q.where(Restaurant.city == city)
        for d, r in db.execute(q.order_by(Dish.id)):
            if veg_type and d.veg_type != veg_type:
                continue
            if allergen and allergen not in d.allergens:
                continue
            if no_allergens and d.allergens:
                continue
            if jain is not None and d.jain_friendly != jain:
                continue
            if max_price and d.price > max_price:
                continue
            if min_price and d.price < min_price:
                continue
            if spice and d.spice_level < spice:
                continue
            return {"id": d.id, "restaurant_id": r.id, "price": d.price, "name": d.name, "city": r.city}
    finally:
        db.close()
    raise LookupError("no dish with those traits")


def sse(response) -> list[tuple[str, dict]]:
    out, cur = [], None
    for line in response.text.splitlines():
        if line.startswith("event:"):
            cur = line[6:].strip()
        elif line.startswith("data:"):
            out.append((cur, json.loads(line[5:])))
    return out


