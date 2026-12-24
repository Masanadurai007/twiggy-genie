from sqlalchemy import select
from sqlalchemy.orm import Session

from src.models.models import Dish, Restaurant


def get(db: Session, restaurant_id: str) -> Restaurant | None:
    return db.get(Restaurant, restaurant_id.strip().upper()) if restaurant_id else None


def list_by_city(db: Session, city: str | None = None) -> list[Restaurant]:
    q = select(Restaurant)
    if city:
        q = q.where(Restaurant.city == city)
    return list(db.scalars(q.order_by(Restaurant.id)))


def get_dish(db: Session, dish_id: str) -> Dish | None:
    return db.get(Dish, dish_id.strip().upper()) if dish_id else None


def dishes_for(db: Session, restaurant_ids: list[str]) -> dict[str, list[Dish]]:
    out: dict[str, list[Dish]] = {rid: [] for rid in restaurant_ids}
    if restaurant_ids:
        for d in db.scalars(select(Dish).where(Dish.restaurant_id.in_(restaurant_ids)).order_by(Dish.id)):
            out[d.restaurant_id].append(d)
    return out


def dishes_by_ids(db: Session, ids: list[str]) -> dict[str, Dish]:
    if not ids:
        return {}
    return {d.id: d for d in db.scalars(select(Dish).where(Dish.id.in_(ids)))}
