from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from src.config import get_settings
from src.database.database import get_db
from src.middleware.auth_middleware import bearer_token, current_user
from src.repository import user_repository as users
from src.schemas.auth_schema import EvalTokenIn, LoginIn, ProfileFields, SignupIn
from src.service import auth_service, memory_service, suggestion_service
from src.utils.errors import AppError

router = APIRouter(prefix="/api", tags=["auth"])
settings = get_settings()


@router.post("/auth/signup", status_code=201)
def signup(body: SignupIn, db: Session = Depends(get_db)):
    data = body.model_dump(exclude={"email", "password"}, exclude_none=True)
    user, token = auth_service.signup(db, body.email, body.password, data)
    return {"token": token, "user": auth_service.user_dict(user)}


@router.post("/auth/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user, token = auth_service.login(db, body.email, body.password)
    return {"token": token, "user": auth_service.user_dict(user)}


@router.post("/auth/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db), _=Depends(current_user)):
    users.revoke_token(db, bearer_token(request))
    db.commit()


@router.get("/me")
def me(user=Depends(current_user)):
    return auth_service.user_dict(user)


@router.put("/me")
def update_me(body: ProfileFields, db: Session = Depends(get_db), user=Depends(current_user)):
    auth_service.apply_profile(user, body.model_dump(exclude_none=True))
    db.merge(user)
    db.commit()
    return auth_service.user_dict(user)


@router.get("/me/usual")
def usual(db: Session = Depends(get_db), user=Depends(current_user)):
    return {"usual": memory_service.usual(db, user)}


@router.get("/me/suggestions")
def suggestions(db: Session = Depends(get_db), user=Depends(current_user)):
    return suggestion_service.suggest(db, user)


@router.post("/eval/token")
def eval_token(body: EvalTokenIn, db: Session = Depends(get_db)):
    """Contract used by Twiggy's automated tests: fresh user with this profile, usable as the MCP bearer token."""
    if not settings.eval_token_enabled:
        raise AppError("disabled", "Test tokens are disabled on this deployment.", 404)
    auth_service.purge_old_eval_users(db)
    profile = body.model_dump(exclude_none=True)
    if "budget" in profile:
        profile["budget"] = int(profile["budget"])
    _, token = auth_service.create_eval_user(db, profile)
    return {"token": token}
