from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from src.database.database import get_db
from src.middleware.auth_middleware import current_user
from src.service import search_service
from src.service.search_service import Filters

router = APIRouter(prefix="/api/restaurants", tags=["restaurants"])


@router.get("")
def list_all(city: str | None = None, db: Session = Depends(get_db), user=Depends(current_user)):
    return {"restaurants": search_service.list_restaurants_plain(db, user, city)}


@router.get("/search")
def search(query: str | None = None, cuisine: str | None = None, dish_query: str | None = None,
           max_price: int | None = Query(None, ge=1), min_rating: float | None = Query(None, ge=0, le=5),
           max_eta_minutes: int | None = Query(None, ge=1), min_spice: int | None = Query(None, ge=1, le=5),
           max_spice: int | None = Query(None, ge=1, le=5), veg_only: bool = False,
           include_closed: bool = False, city: str | None = None, limit: int = Query(8, ge=1, le=25),
           db: Session = Depends(get_db), user=Depends(current_user)):
    f = Filters(query=query, cuisine=cuisine, dish_query=dish_query, max_price=max_price,
                min_rating=min_rating, max_eta_minutes=max_eta_minutes, min_spice=min_spice,
                max_spice=max_spice, veg_only=veg_only, include_closed=include_closed, city=city, limit=limit)
    return search_service.search_with_hint(db, user, f)


@router.get("/{restaurant_id}/menu")
def menu(restaurant_id: str, safe_only: bool = False, db: Session = Depends(get_db), user=Depends(current_user)):
    return search_service.menu(db, user, restaurant_id, safe_only)
