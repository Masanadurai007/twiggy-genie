from sqlalchemy import select, update
from sqlalchemy.orm import Session

from src.models.models import Confirmation, Order, OrderEvent
from src.utils.helper import utcnow

ACTIVE = ("PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY")


def get_order(db: Session, order_id: str) -> Order | None:
    return db.get(Order, order_id.strip().upper()) if order_id else None


def list_for_user(db: Session, user_id: str, limit: int = 50) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.user_id == user_id)
                           .order_by(Order.created_at.desc()).limit(limit)))


def latest_active(db: Session, user_id: str) -> Order | None:
    return db.scalar(select(Order).where(Order.user_id == user_id, Order.status.in_(ACTIVE))
                     .order_by(Order.created_at.desc()))


def all_active(db: Session) -> list[Order]:
    return list(db.scalars(select(Order).where(Order.status.in_(ACTIVE))))


def events_after(db: Session, order_id: str, after_id: int = 0) -> list[OrderEvent]:
    return list(db.scalars(select(OrderEvent).where(OrderEvent.order_id == order_id, OrderEvent.id > after_id)
                           .order_by(OrderEvent.id)))


def transition(db: Session, order: Order, old: str, new: str, message: str) -> bool:
    """Compare-and-set so two workers can never record the same transition twice."""
    res = db.execute(update(Order).where(Order.id == order.id, Order.status == old)
                     .values(status=new, updated_at=utcnow()))
    if res.rowcount == 1:
        db.add(OrderEvent(order_id=order.id, status=new, message=message))
        order.status = new
        return True
    return False


# --- confirmations ---------------------------------------------------------
def get_confirmation(db: Session, cid: str) -> Confirmation | None:
    return db.get(Confirmation, cid.strip()) if cid else None


def invalidate_open(db: Session, user_id: str) -> None:
    db.execute(update(Confirmation).where(Confirmation.user_id == user_id, Confirmation.used_at.is_(None),
                                          Confirmation.invalidated_at.is_(None))
               .values(invalidated_at=utcnow()))


def claim_confirmation(db: Session, cid: str, user_id: str) -> bool:
    """Atomically mark a confirmation used. Exactly one concurrent caller can win."""
    res = db.execute(update(Confirmation).where(Confirmation.id == cid, Confirmation.user_id == user_id,
                                                Confirmation.used_at.is_(None),
                                                Confirmation.invalidated_at.is_(None))
                     .values(used_at=utcnow()))
    return res.rowcount == 1
