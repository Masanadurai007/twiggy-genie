import secrets
from datetime import datetime, timezone


def utcnow() -> datetime:
    """Naive UTC timestamps everywhere (SQLite drops tzinfo, Postgres is happy either way)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def iso(dt: datetime | None) -> str | None:
    return dt.isoformat(timespec="seconds") + "Z" if dt else None


def new_id(prefix: str, nbytes: int = 5) -> str:
    return f"{prefix}{secrets.token_hex(nbytes).upper()}"
