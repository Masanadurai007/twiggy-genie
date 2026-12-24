from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from src.database.database import get_db
from src.middleware.auth_middleware import current_user
from src.schemas.cart_schema import CartAddIn
from src.service import cart_service

router = APIRouter(prefix="/api/cart", tags=["cart"])


@router.get("")
def view(db: Session = Depends(get_db), user=Depends(current_user)):
    return cart_service.cart_view(db, user)


@router.post("/items")
def add(body: CartAddIn, db: Session = Depends(get_db), user=Depends(current_user)):
    return cart_service.add_item(db, user, body.dish_id, body.quantity, body.mode, body.replace_cart)


@router.delete("")
def clear(db: Session = Depends(get_db), user=Depends(current_user)):
    return cart_service.clear(db, user)
