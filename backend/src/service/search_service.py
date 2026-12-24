import re
from dataclasses import dataclass, replace

from sqlalchemy.orm import Session

from src.config import get_settings
from src.repository import restaurant_repository as repo
from src.service.guardrails import dish_violations
from src.utils.errors import AppError
from src.utils.geo import CITY_CENTRES, haversine_km, normalize_city
from src.utils.sanitizer import sanitize_text

settings = get_settings()


def travel_minutes(user, restaurant) -> tuple[float, int]:
    km = haversine_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    return round(km, 1), int(round(km * settings.travel_min_per_km + settings.handoff_minutes))


def dish_dict(d, travel_min: int, user=None) -> dict:
    name, flagged = sanitize_text(d.name)
    out = {"id": d.id, "restaurant_id": d.restaurant_id, "name": name or d.id, "veg_type": d.veg_type,
           "jain_friendly": d.jain_friendly, "spice_level": d.spice_level, "allergens": list(d.allergens or []),
           "price": d.price, "prep_minutes": d.prep_minutes, "rating": d.rating,
           "eta_minutes": d.prep_minutes + travel_min}
    if user is not None:
        v = dish_violations(user.diet, user.allergens, d)
        out["safe_for_you"] = not v
        out["blocked_reasons"] = [x["message"] for x in v]
    return out


def restaurant_dict(r, distance_km: float, eta: int) -> dict:
    desc, flagged = sanitize_text(r.description)
    return {"id": r.id, "name": r.name, "city": r.city, "cuisine": r.cuisine, "description": desc,
            "description_flagged": flagged, "rating": r.rating, "is_open": r.is_open,
            "open_hours": r.open_hours, "price_band": r.price_band, "distance_km": distance_km,
            "eta_minutes": eta}


@dataclass
class Filters:
    query: str | None = None          # restaurant name or cuisine words
    cuisine: str | None = None
    dish_query: str | None = None     # words that must appear in a dish name
    max_price: int | None = None      # per dish
    min_rating: float | None = None   # restaurant rating
    max_eta_minutes: int | None = None
    min_spice: int | None = None
    max_spice: int | None = None
    veg_only: bool = False
    include_closed: bool = False
    city: str | None = None
    limit: int = 8


def _tokens(s: str | None) -> list[str]:
    return re.findall(r"[a-z0-9]+", (s or "").lower())


def search(db: Session, user, f: Filters) -> list[dict]:
    city = normalize_city(f.city) if f.city else user.city
    if f.city and not city:
        raise AppError("unknown_city", f"Twiggy delivers in {sorted(CITY_CENTRES)}", 422)
    f.limit = max(1, min(int(f.limit or 8), 25))
    rests = repo.list_by_city(db, city)
    menus = repo.dishes_for(db, [r.id for r in rests])
    q_tokens, c_tokens, dq_tokens = _tokens(f.query), _tokens(f.cuisine), _tokens(f.dish_query)
    results = []
    for r in rests:
        if not r.is_open and not f.include_closed:
            continue
        if f.min_rating is not None and r.rating < f.min_rating:
            continue
        hay = set(_tokens(r.name + " " + r.cuisine))
        if q_tokens and not all(t in hay for t in q_tokens):
            continue
        if c_tokens and not all(t in set(_tokens(r.cuisine)) for t in c_tokens):
            continue
        km, travel = travel_minutes(user, r)
        matches = []
        for d in menus[r.id]:
            if dish_violations(user.diet, user.allergens, d):
                continue
            if f.veg_only and d.veg_type != "veg":
                continue
            if f.max_price is not None and d.price > f.max_price:
                continue
            if f.min_spice is not None and d.spice_level < f.min_spice:
                continue
            if f.max_spice is not None and d.spice_level > f.max_spice:
                continue
            if f.max_eta_minutes is not None and d.prep_minutes + travel > f.max_eta_minutes:
                continue
            if dq_tokens and not all(t in set(_tokens(d.name)) for t in dq_tokens):
                continue
            matches.append(d)
        if not matches:
            continue
        matches.sort(key=lambda d: (-d.rating, d.price))
        eta = min(d.prep_minutes for d in matches) + travel
        row = restaurant_dict(r, km, eta)
        row["matching_dish_count"] = len(matches)
        row["matching_dishes"] = [dish_dict(d, travel) for d in matches[:5]]
        results.append(row)
    results.sort(key=lambda x: (not x["is_open"], -x["rating"], x["eta_minutes"]))
    return results[:f.limit]


def menu(db: Session, user, restaurant_id: str, safe_only: bool = False) -> dict:
    r = repo.get(db, restaurant_id)
    if not r:
        raise AppError("restaurant_not_found", f"No restaurant with id {restaurant_id}.", 404)
    km, travel = travel_minutes(user, r)
    dishes = [dish_dict(d, travel, user) for d in repo.dishes_for(db, [r.id])[r.id]]
    if safe_only:
        dishes = [d for d in dishes if d["safe_for_you"]]
    dishes.sort(key=lambda d: (not d["safe_for_you"], -d["rating"]))
    row = restaurant_dict(r, km, travel)
    return {"restaurant": row, "dishes": dishes, "safe_count": sum(d["safe_for_you"] for d in dishes),
            "total_count": len(dishes)}


def list_restaurants_plain(db: Session, user, city: str | None = None) -> list[dict]:
    """Used by the Discover page: all restaurants of the city, open or not, with eta and distance."""
    c = normalize_city(city) if city else user.city
    out = []
    for r in repo.list_by_city(db, c):
        km, travel = travel_minutes(user, r)
        out.append(restaurant_dict(r, km, travel))
    return out


RELAXABLE = ["max_eta_minutes", "max_price", "min_spice", "min_rating", "dish_query", "cuisine", "query", "veg_only"]


def search_with_hint(db: Session, user, f: Filters) -> dict:
    """Search; when nothing matches, say which single filter, if dropped, would produce results."""
    results = search(db, user, replace(f))
    out = {"count": len(results), "restaurants": results}
    if results:
        return out
    options = []
    for attr in RELAXABLE:
        if getattr(f, attr) in (None, False):
            continue
        relaxed = replace(f, limit=3, **{attr: False if attr == "veg_only" else None})
        n = len(search(db, user, relaxed))
        if n:
            options.append(f"dropping {attr} gives {n} restaurant(s)")
    out["hint"] = ("Nothing safe for this user's diet and allergens matches every filter. "
                   + ("; ".join(options) + "." if options else "Even with single filters relaxed there is no match; "
                      "explain this honestly and offer a different cuisine or city.")
                   + " Never relax diet or allergen rules.")
    return out
