from datetime import timedelta

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from src.models.models import ApiToken, User
from src.utils.helper import utcnow
from src.utils.security import hash_token


def get_by_id(db: Session, user_id: str) -> User | None:
    return db.get(User, user_id)


def get_by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email.lower()))


def add(db: Session, user: User) -> User:
    db.add(user)
    db.flush()
    return user


def add_token(db: Session, user_id: str, token: str, ttl_hours: int, kind: str = "login") -> ApiToken:
    row = ApiToken(token_hash=hash_token(token), user_id=user_id, kind=kind,
                   expires_at=utcnow() + timedelta(hours=ttl_hours))
    db.add(row)
    db.flush()
    return row


def user_for_token(db: Session, token: str) -> User | None:
    row = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(token)))
    if not row or row.revoked or row.expires_at < utcnow():
        return None
    return db.get(User, row.user_id)


def revoke_token(db: Session, token: str) -> None:
    row = db.scalar(select(ApiToken).where(ApiToken.token_hash == hash_token(token)))
    if row:
        row.revoked = True


def delete_expired_eval_users(db: Session, older_than_hours: int) -> int:
    cutoff = utcnow() - timedelta(hours=older_than_hours)
    ids = list(db.scalars(select(User.id).where(User.is_eval.is_(True), User.created_at < cutoff)))
    if ids:
        from src.models.models import Cart, ChatSession, Confirmation, Order
        for model in (ChatSession, Confirmation, Order, Cart, ApiToken):
            db.execute(delete(model).where(model.user_id.in_(ids)))
        db.execute(delete(User).where(User.id.in_(ids)))
    return len(ids)
