"""Order lifecycle. The confirmation id is enforced here, in code, because a language model can be
tricked, can hallucinate, and can be talked into things. Code that checks a database row cannot."""
from datetime import timedelta

from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.models import Confirmation, Order, OrderEvent, OrderItem
from src.repository import cart_repository as carts
from src.repository import order_repository as orders
from src.repository import restaurant_repository as rrepo
from src.service import cart_service, guardrails
from src.service.simulator import advance_order
from src.utils.errors import AppError
from src.utils.helper import iso, new_id, utcnow

settings = get_settings()
STATUSES = ["PLACED", "ACCEPTED", "PREPARING", "OUT_FOR_DELIVERY", "DELIVERED"]
CANCELLABLE = ("PLACED", "ACCEPTED")


def _validate_cart_for_order(db: Session, user, view: dict) -> None:
    if not view["items"]:
        raise AppError("cart_empty", "Your cart is empty. Add a dish first.", 422)
    rest = rrepo.get(db, view["restaurant"]["id"])
    guardrails.assert_restaurant_open(rest)
    for issue in view["issues"]:
        if issue["code"] in ("allergen_conflict", "diet_conflict"):
            raise AppError(issue["code"], issue["message"], 422, {"issues": view["issues"]})


def preview_order(db: Session, user) -> dict:
    view = cart_service.cart_view(db, user)
    _validate_cart_for_order(db, user, view)
    reasons = guardrails.order_reasons(view["total"], user.budget, settings.high_value_threshold)
    orders.invalidate_open(db, user.id)           # a newer preview supersedes older ones
    conf = Confirmation(id=new_id("cnf_", 6), user_id=user.id, restaurant_id=view["restaurant"]["id"],
                        cart_hash=cart_service.cart_hash(user, view), total=view["total"], reasons=reasons,
                        expires_at=utcnow() + timedelta(seconds=settings.confirmation_ttl_seconds))
    db.add(conf)
    db.commit()
    return {"confirmation_id": conf.id, "expires_at": iso(conf.expires_at),
            "expires_in_seconds": settings.confirmation_ttl_seconds, "restaurant": view["restaurant"],
            "items": view["items"], "subtotal": view["subtotal"], "delivery_fee": view["delivery_fee"],
            "total": view["total"], "eta_minutes": view["eta_minutes"], "delivery_address": user.address,
            "requires_acknowledgement": bool(reasons), "acknowledgement_reasons": reasons,
            "budget": user.budget,
            "next_step": ("Show this summary and ask the user for an explicit yes. "
                          + ("The total is above budget or above ₹%d, so after the first yes ask once more and "
                             "only then call place_order with acknowledge=true." % settings.high_value_threshold
                             if reasons else "Then call place_order with this confirmation_id."))}


def place_order(db: Session, user, confirmation_id: str, acknowledge: bool = False) -> dict:
    conf = orders.get_confirmation(db, confirmation_id or "")
    # Same answer for "does not exist" and "belongs to someone else": never leak other users' ids.
    if not conf or conf.user_id != user.id:
        raise AppError("confirmation_invalid", "That confirmation id is not valid. Call preview_order first.", 422)
    if conf.used_at:
        raise AppError("confirmation_used", "That confirmation id was already used.", 409,
                       {"order_id": conf.order_id})
    if conf.invalidated_at:
        raise AppError("confirmation_superseded", "A newer preview replaced this one. Call preview_order again.", 409)
    if utcnow() > conf.expires_at:
        raise AppError("confirmation_expired", "That confirmation expired. Call preview_order again.", 409)

    view = cart_service.cart_view(db, user)
    _validate_cart_for_order(db, user, view)
    if cart_service.cart_hash(user, view) != conf.cart_hash:
        raise AppError("cart_changed", "The cart or address changed after the preview. Call preview_order again.", 409)
    reasons = guardrails.order_reasons(view["total"], user.budget, settings.high_value_threshold)
    if reasons and not acknowledge:
        raise AppError("acknowledgement_required",
                       "This order is over the user's budget or above ₹%d. Ask the user again explicitly, then retry "
                       "with acknowledge=true." % settings.high_value_threshold, 409,
                       {"reasons": reasons, "total": view["total"], "budget": user.budget})

    try:
        if not orders.claim_confirmation(db, conf.id, user.id):   # atomic single use
            raise AppError("confirmation_used", "That confirmation id was already used.", 409)
        order = Order(id=new_id("TW-", 4), user_id=user.id, restaurant_id=view["restaurant"]["id"],
                      restaurant_name=view["restaurant"]["name"], status="PLACED", subtotal=view["subtotal"],
                      delivery_fee=view["delivery_fee"], total=view["total"], address=user.address,
                      lat=user.lat, lng=user.lng, eta_minutes=view["eta_minutes"] or 0, confirmation_id=conf.id)
        for i in view["items"]:
            order.items.append(OrderItem(dish_id=i["dish_id"], name=i["name"], unit_price=i["unit_price"],
                                         quantity=i["quantity"], veg_type=i["veg_type"], allergens=i["allergens"]))
        db.add(order)
        db.add(OrderEvent(order_id=order.id, status="PLACED", message="Order placed"))
        conf.order_id = order.id
        carts.clear(db, carts.get_or_create(db, user.id))
        db.commit()
    except Exception:
        db.rollback()
        raise
    return order_dict(db, order)


def order_dict(db: Session, order: Order) -> dict:
    events = orders.events_after(db, order.id)
    return {"order_id": order.id, "status": order.status, "restaurant_id": order.restaurant_id,
            "restaurant_name": order.restaurant_name, "items": [
                {"dish_id": i.dish_id, "name": i.name, "quantity": i.quantity, "unit_price": i.unit_price}
                for i in order.items],
            "subtotal": order.subtotal, "delivery_fee": order.delivery_fee, "total": order.total,
            "address": order.address, "eta_minutes": order.eta_minutes, "created_at": iso(order.created_at),
            "can_cancel": order.status in CANCELLABLE,
            "timeline": [{"status": e.status, "message": e.message, "at": iso(e.created_at)} for e in events]}


def _owned(db: Session, user, order_id: str | None) -> Order:
    order = orders.get_order(db, order_id) if order_id else orders.latest_active(db, user.id)
    if not order or order.user_id != user.id:          # other users' orders look like "not found"
        raise AppError("order_not_found", "No such order for your account." if order_id
                       else "You have no active order.", 404)
    return order


def track_order(db: Session, user, order_id: str | None = None) -> dict:
    order = _owned(db, user, order_id)
    advance_order(db, order)          # lazy simulation: correct even if the background loop is down
    db.commit()
    return order_dict(db, order)


def cancel_order(db: Session, user, order_id: str) -> dict:
    order = _owned(db, user, order_id)
    advance_order(db, order)
    if order.status == "CANCELLED":
        db.commit()
        return order_dict(db, order)                    # idempotent
    if order.status not in CANCELLABLE:
        db.commit()
        raise AppError("cannot_cancel", f"The order is already {order.status} and can no longer be cancelled.",
                       409, {"status": order.status})
    if orders.transition(db, order, order.status, "CANCELLED", "Cancelled by customer"):
        db.commit()
    else:                                                # lost a race with the simulator
        db.rollback()
        order = _owned(db, user, order_id)
        if order.status != "CANCELLED":
            raise AppError("cannot_cancel", f"The order is already {order.status}.", 409)
    return order_dict(db, order)


def list_orders(db: Session, user) -> list[dict]:
    out = []
    for o in orders.list_for_user(db, user.id):
        advance_order(db, o)
        out.append(order_dict(db, o))
    db.commit()
    return out
