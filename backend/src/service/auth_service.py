import secrets

from sqlalchemy.orm import Session

from src.config import get_settings
from src.models.models import User
from src.repository import user_repository as users
from src.service.guardrails import ALLERGENS, DIETS, normalize_allergens, normalize_diet
from src.utils.errors import AppError
from src.utils.geo import CITY_CENTRES, normalize_city
from src.utils.helper import new_id
from src.utils.security import hash_password, new_token, verify_password

settings = get_settings()


def user_dict(u: User) -> dict:
    return {"id": u.id, "email": u.email, "name": u.name, "address": u.address, "city": u.city,
            "lat": u.lat, "lng": u.lng, "diet": u.diet, "allergens": list(u.allergens or []),
            "budget": u.budget}


def apply_profile(user: User, data: dict) -> None:
    """Validate and apply profile fields. Only keys present in `data` change."""
    if data.get("diet") is not None:
        diet = normalize_diet(data["diet"])
        if not diet:
            raise AppError("invalid_diet", f"diet must be one of {DIETS}", 422, {"allowed": DIETS})
        user.diet = diet
    if data.get("allergens") is not None:
        user.allergens = normalize_allergens(data["allergens"])
    city_changed = False
    if data.get("city") is not None:
        city = normalize_city(data["city"])
        if not city:
            raise AppError("unknown_city", f"Twiggy delivers in {sorted(CITY_CENTRES)}", 422,
                           {"allowed": sorted(CITY_CENTRES)})
        city_changed = city != user.city or not user.lat
        user.city = city
    if data.get("budget") is not None:
        b = int(data["budget"])
        if not 1 <= b <= 100000:
            raise AppError("invalid_budget", "budget must be between 1 and 100000 rupees", 422)
        user.budget = b
    if data.get("name") is not None:
        user.name = str(data["name"]).strip()[:120]
    if data.get("address") is not None:
        user.address = str(data["address"]).strip()[:400]
    lat, lng = data.get("lat"), data.get("lng")
    if lat is not None and lng is not None:
        if not (-90 <= float(lat) <= 90 and -180 <= float(lng) <= 180):
            raise AppError("invalid_location", "lat/lng out of range", 422)
        user.lat, user.lng = float(lat), float(lng)
    elif city_changed:
        user.lat, user.lng = CITY_CENTRES[user.city]
    if not user.address:
        user.address = f"Central {user.city}"


def signup(db: Session, email: str, password: str, profile: dict) -> tuple[User, str]:
    email = email.strip().lower()
    if users.get_by_email(db, email):
        raise AppError("email_taken", "An account with this email already exists.", 409)
    user = User(id=new_id("U", 8), email=email, password_hash=hash_password(password),
                city="Bengaluru", diet="nonveg", allergens=[], budget=500)
    user.lat, user.lng = CITY_CENTRES["Bengaluru"]
    apply_profile(user, profile)
    users.add(db, user)
    token = new_token()
    users.add_token(db, user.id, token, settings.token_ttl_hours)
    db.commit()
    return user, token


def login(db: Session, email: str, password: str) -> tuple[User, str]:
    user = users.get_by_email(db, email.strip().lower())
    if not user or not verify_password(password, user.password_hash):
        raise AppError("invalid_credentials", "Email or password is incorrect.", 401)
    token = new_token()
    users.add_token(db, user.id, token, settings.token_ttl_hours)
    db.commit()
    return user, token


def create_eval_user(db: Session, profile: dict) -> tuple[User, str]:
    """Fresh, isolated user for automated tests. Cannot log in with a password."""
    uid = new_id("E", 8)
    user = User(id=uid, email=f"{uid.lower()}@eval.twiggy.local", password_hash="!", is_eval=True,
                city="Bengaluru", diet="nonveg", allergens=[], budget=500)
    user.lat, user.lng = CITY_CENTRES["Bengaluru"]
    apply_profile(user, {"diet": "nonveg", "budget": 500, **{k: v for k, v in profile.items() if v is not None}})
    users.add(db, user)
    token = new_token()
    users.add_token(db, uid, token, settings.token_ttl_hours, kind="eval")
    db.commit()
    return user, token


def purge_old_eval_users(db: Session) -> int:
    n = users.delete_expired_eval_users(db, settings.eval_user_ttl_hours)
    db.commit()
    return n


def secrets_compare(a: str, b: str) -> bool:
    return secrets.compare_digest(a.encode(), b.encode())
