"""Order-status simulator. Status is a pure function of time since PLACED, so it is restart-safe,
and transitions are compare-and-set so two workers cannot double-record an event."""
import asyncio
import logging

from src.config import get_settings
from src.database.database import SessionLocal
from src.repository import order_repository as orders
from src.utils.helper import utcnow

log = logging.getLogger("twiggy.simulator")
settings = get_settings()

FLOW = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
MESSAGES = {
    "ACCEPTED": "Restaurant accepted your order",
    "PREPARING": "Your food is being prepared",
    "OUT_FOR_DELIVERY": "Your order is out for delivery",
    "DELIVERED": "Delivered. Enjoy your meal!",
}


def _target(elapsed: float) -> str:
    s = settings
    if elapsed >= s.sim_deliver_s:
        return "DELIVERED"
    if elapsed >= s.sim_out_s:
        return "OUT_FOR_DELIVERY"
    if elapsed >= s.sim_prepare_s:
        return "PREPARING"
    if elapsed >= s.sim_accept_s:
        return "ACCEPTED"
    return "PLACED"


def advance_order(db, order) -> bool:
    if order.status not in orders.ACTIVE:
        return False
    target = _target((utcnow() - order.created_at).total_seconds())
    changed = False
    while order.status != target and order.status in FLOW:
        nxt = FLOW[FLOW.index(order.status) + 1]
        if not orders.transition(db, order, order.status, nxt, MESSAGES[nxt]):
            break
        changed = True
    return changed


def tick() -> int:
    db = SessionLocal()
    try:
        n = 0
        for o in orders.all_active(db):
            if advance_order(db, o):
                n += 1
        db.commit()
        return n
    except Exception:
        db.rollback()
        log.exception("simulator tick failed")
        return 0
    finally:
        db.close()


async def run_loop(stop: asyncio.Event) -> None:
    while not stop.is_set():
        await asyncio.to_thread(tick)
        try:
            await asyncio.wait_for(stop.wait(), timeout=1.0)
        except asyncio.TimeoutError:
            pass
