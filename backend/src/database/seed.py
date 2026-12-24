"""Idempotent seed from the dataset. Ids are kept exactly as given (R001.., D0001..)."""
import json
import logging
from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.models import Dish, Restaurant
from src.service.guardrails import normalize_allergens

log = logging.getLogger("twiggy.seed")


def seed(db: Session, force: bool = False) -> dict:
    data = Path(get_settings().data_dir)
    existing = db.scalar(select(func.count()).select_from(Restaurant))
    if existing and not force:
        return {"restaurants": existing, "skipped": True}
    restaurants = json.loads((data / "restaurants.json").read_text(encoding="utf-8"))
    dishes = json.loads((data / "dishes.json").read_text(encoding="utf-8"))
    for r in restaurants:
        db.merge(Restaurant(id=r["id"], name=r["name"], city=r["city"], cuisine=r["cuisine"],
                            description=r.get("description", ""), lat=float(r["lat"]), lng=float(r["lng"]),
                            rating=float(r.get("rating", 0)), open_hours=r.get("open_hours", ""),
                            is_open=bool(r.get("is_open", True)), price_band=int(r.get("price_band", 2))))
    db.flush()
    for d in dishes:
        db.merge(Dish(id=d["id"], restaurant_id=d["restaurant_id"], name=d["name"], veg_type=d["veg_type"],
                      jain_friendly=bool(d.get("jain_friendly", False)), spice_level=int(d.get("spice_level", 1)),
                      allergens=normalize_allergens(d.get("allergens", [])), price=int(d["price"]),
                      prep_minutes=int(d["prep_minutes"]), rating=float(d.get("rating", 0))))
    db.commit()
    log.info("seeded %d restaurants, %d dishes", len(restaurants), len(dishes))
    return {"restaurants": len(restaurants), "dishes": len(dishes), "skipped": False}
