from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.models import Cart, CartItem


def get_or_create(db: Session, user_id: str) -> Cart:
    cart = db.scalar(select(Cart).where(Cart.user_id == user_id))
    if not cart:
        cart = Cart(user_id=user_id)
        db.add(cart)
        db.flush()
        db.refresh(cart)
    return cart


def clear(db: Session, cart: Cart) -> None:
    for item in list(cart.items):
        db.delete(item)
    cart.items.clear()
    cart.restaurant_id = None
    db.flush()


def find_item(cart: Cart, dish_id: str) -> CartItem | None:
    return next((i for i in cart.items if i.dish_id == dish_id), None)
