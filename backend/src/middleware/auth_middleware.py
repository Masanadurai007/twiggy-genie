from fastapi import Depends, Request
from sqlalchemy.orm import Session

from src.database.database import get_db
from src.models.models import User
from src.repository import user_repository as users
from src.utils.errors import AppError


def bearer_token(request: Request) -> str | None:
    h = request.headers.get("authorization", "")
    if h[:7].lower() == "bearer " and h[7:].strip():
        return h[7:].strip()
    return None


def current_user(request: Request, db: Session = Depends(get_db)) -> User:
    token = bearer_token(request)
    if not token:
        raise AppError("unauthorized", "Missing bearer token.", 401)
    user = users.user_for_token(db, token)
    if not user:
        raise AppError("unauthorized", "Token is invalid or expired.", 401)
    return user
