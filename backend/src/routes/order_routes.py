import asyncio
import json

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from src.database.database import SessionLocal, get_db
from src.middleware.auth_middleware import current_user
from src.repository import order_repository as orders
from src.schemas.cart_schema import PlaceOrderIn
from src.service import order_service
from src.service.simulator import advance_order
from src.utils.errors import AppError
from src.utils.helper import iso

router = APIRouter(prefix="/api/orders", tags=["orders"])
TERMINAL = ("DELIVERED", "CANCELLED")


@router.post("/preview")
def preview(db: Session = Depends(get_db), user=Depends(current_user)):
    return order_service.preview_order(db, user)


@router.post("", status_code=201)
def place(body: PlaceOrderIn, db: Session = Depends(get_db), user=Depends(current_user)):
    return order_service.place_order(db, user, body.confirmation_id, body.acknowledge)


@router.get("")
def list_orders(db: Session = Depends(get_db), user=Depends(current_user)):
    return {"orders": order_service.list_orders(db, user)}


@router.get("/active")
def active(db: Session = Depends(get_db), user=Depends(current_user)):
    o = orders.latest_active(db, user.id)
    return {"order": order_service.track_order(db, user, o.id) if o else None}


@router.get("/{order_id}")
def get_order(order_id: str, db: Session = Depends(get_db), user=Depends(current_user)):
    return order_service.track_order(db, user, order_id)


@router.post("/{order_id}/cancel")
def cancel(order_id: str, db: Session = Depends(get_db), user=Depends(current_user)):
    return order_service.cancel_order(db, user, order_id)


def _poll(order_id: str, user_id: str, after: int):
    db = SessionLocal()
    try:
        order = orders.get_order(db, order_id)
        if not order or order.user_id != user_id:
            return None, [], after
        advance_order(db, order)
        db.commit()
        evs = orders.events_after(db, order_id, after)
        return order.status, [{"id": e.id, "status": e.status, "message": e.message, "at": iso(e.created_at)}
                              for e in evs], (evs[-1].id if evs else after)
    finally:
        db.close()


@router.get("/{order_id}/events")
async def events(order_id: str, request: Request, user=Depends(current_user)):
    """Server-sent events: every status change of this order, pushed live (G3)."""
    status, first, last = await asyncio.to_thread(_poll, order_id, user.id, 0)
    if status is None:
        raise AppError("order_not_found", "No such order for your account.", 404)

    async def stream():
        after, idle, pending, st = 0, 0, first, status
        while True:
            for ev in pending:
                after = ev["id"]
                yield f"event: status\ndata: {json.dumps(ev)}\n\n"
            if st in TERMINAL or await request.is_disconnected():
                yield "event: end\ndata: {}\n\n"
                return
            await asyncio.sleep(1)
            idle += 1
            if idle % 15 == 0:
                yield ": keep-alive\n\n"
            st, pending, after = await asyncio.to_thread(_poll, order_id, user.id, after)
            if st is None:
                return

    return StreamingResponse(stream(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
