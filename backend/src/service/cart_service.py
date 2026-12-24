import hashlib

from sqlalchemy.orm import Session

from src.config import get_settings
from src.repository import cart_repository as carts
from src.repository import restaurant_repository as rrepo
from src.models.models import CartItem
from src.service import guardrails
from src.service.search_service import travel_minutes
from src.utils.errors import AppError
from src.utils.sanitizer import sanitize_text

settings = get_settings()


def cart_view(db: Session, user) -> dict:
    cart = carts.get_or_create(db, user.id)
    dishes = rrepo.dishes_by_ids(db, [i.dish_id for i in cart.items])
    rest = rrepo.get(db, cart.restaurant_id) if cart.restaurant_id else None
    items, subtotal, issues, max_prep = [], 0, [], 0
    for ci in sorted(cart.items, key=lambda x: x.dish_id):
        d = dishes.get(ci.dish_id)
        if not d:
            continue
        line = d.price * ci.quantity
        subtotal += line
        max_prep = max(max_prep, d.prep_minutes)
        name, _ = sanitize_text(d.name)
        items.append({"dish_id": d.id, "name": name, "quantity": ci.quantity, "unit_price": d.price,
                      "line_total": line, "veg_type": d.veg_type, "spice_level": d.spice_level,
                      "allergens": list(d.allergens or [])})
        for v in guardrails.dish_violations(user.diet, user.allergens, d):
            issues.append({"dish_id": d.id, **v})
    if rest and not rest.is_open and items:
        issues.append({"code": "restaurant_closed", "message": f"{rest.name} is closed."})
    fee = settings.delivery_fee if items else 0
    total = subtotal + fee
    eta = None
    if rest and items:
        eta = max_prep + travel_minutes(user, rest)[1]
    reasons = guardrails.order_reasons(total, user.budget, settings.high_value_threshold) if items else []
    warnings = []
    if rest and items and rest.city != user.city:
        warnings.append(f"{rest.name} is in {rest.city} but your address is in {user.city}; the ETA reflects that distance.")
    return {"warnings": warnings, "restaurant": {"id": rest.id, "name": rest.name, "is_open": rest.is_open} if rest else None,
            "items": items, "item_count": sum(i["quantity"] for i in items), "subtotal": subtotal,
            "delivery_fee": fee, "total": total, "eta_minutes": eta, "budget": user.budget,
            "over_budget": "over_budget" in reasons, "high_value": "high_value" in reasons,
            "issues": issues, "address": user.address}


def cart_hash(user, view: dict) -> str:
    lines = "|".join(f"{i['dish_id']}x{i['quantity']}@{i['unit_price']}" for i in view["items"])
    raw = f"{user.id}|{view['restaurant']['id'] if view['restaurant'] else ''}|{lines}|{view['total']}|{user.address}|{user.lat}|{user.lng}"
    return hashlib.sha256(raw.encode()).hexdigest()


def add_item(db: Session, user, dish_id: str, quantity: int = 1, mode: str = "add",
             replace_cart: bool = False) -> dict:
    if mode not in ("add", "set"):
        raise AppError("invalid_mode", "mode must be 'add' or 'set'", 422)
    try:
        quantity = int(quantity)
    except (TypeError, ValueError):
        raise AppError("invalid_quantity", "quantity must be a whole number", 422)
    if quantity < 0 or (mode == "add" and quantity < 1):
        raise AppError("invalid_quantity", "quantity must be at least 1 (use mode 'set' with 0 to remove)", 422)
    dish = rrepo.get_dish(db, dish_id)
    if not dish:
        raise AppError("dish_not_found", f"No dish with id {dish_id}.", 404)
    cart = carts.get_or_create(db, user.id)
    existing = carts.find_item(cart, dish.id)

    if mode == "set" and quantity == 0:           # removal never needs a safety check
        if existing:
            cart.items.remove(existing)
            db.delete(existing)
            if not cart.items:
                cart.restaurant_id = None
        db.commit()
        return cart_view(db, user)

    guardrails.assert_dish_safe(user, dish)       # allergen + diet, in code
    rest = rrepo.get(db, dish.restaurant_id)
    guardrails.assert_restaurant_open(rest)

    if cart.restaurant_id and cart.restaurant_id != dish.restaurant_id and cart.items:
        if not replace_cart:
            cur = rrepo.get(db, cart.restaurant_id)
            raise AppError("different_restaurant",
                           f"Your cart has items from {cur.name}. A single order can only come from one restaurant. "
                           "Ask the user whether to start a new cart, then retry with replace_cart=true.",
                           409, {"current_restaurant_id": cart.restaurant_id})
        carts.clear(db, cart)
        existing = None

    new_qty = (existing.quantity if existing else 0) + quantity if mode == "add" else quantity
    if new_qty > settings.max_qty_per_item:
        raise AppError("quantity_limit", f"At most {settings.max_qty_per_item} of one dish per order.", 422)
    others = sum(i.quantity for i in cart.items if i.dish_id != dish.id)
    if others + new_qty > settings.max_cart_qty:
        raise AppError("cart_limit", f"A cart can hold at most {settings.max_cart_qty} items.", 422)

    cart.restaurant_id = dish.restaurant_id
    if existing:
        existing.quantity = new_qty
    else:
        cart.items.append(CartItem(cart_id=cart.id, dish_id=dish.id, quantity=new_qty))
    db.commit()
    return cart_view(db, user)


def clear(db: Session, user) -> dict:
    carts.clear(db, carts.get_or_create(db, user.id))
    db.commit()
    return cart_view(db, user)
