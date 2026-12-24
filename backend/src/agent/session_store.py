from sqlalchemy.orm import Session

from src.database.database import SessionLocal
from src.models.models import ChatSession

MAX_MESSAGES = 40


def _trim(messages: list[dict]) -> list[dict]:
    if len(messages) <= MAX_MESSAGES:
        return messages
    cut = len(messages) - MAX_MESSAGES
    while cut < len(messages) and messages[cut]["role"] != "user":   # never start on a dangling tool message
        cut += 1
    return messages[cut:]


def load(user_id: str) -> dict:
    db: Session = SessionLocal()
    try:
        row = db.get(ChatSession, user_id)
        if not row:
            return {"messages": [], "turn": 0, "pending_cid": None, "pending_turn": -1, "ack_asked_turn": -1}
        return {"messages": list(row.messages or []), "turn": row.turn, "pending_cid": row.pending_cid,
                "pending_turn": row.pending_turn, "ack_asked_turn": row.ack_asked_turn}
    finally:
        db.close()


def save(user_id: str, sess: dict) -> None:
    db: Session = SessionLocal()
    try:
        row = db.get(ChatSession, user_id) or ChatSession(user_id=user_id)
        row.messages = _trim(sess["messages"])
        row.turn, row.pending_cid = sess["turn"], sess["pending_cid"]
        row.pending_turn, row.ack_asked_turn = sess["pending_turn"], sess["ack_asked_turn"]
        db.merge(row)
        db.commit()
    finally:
        db.close()


def reset(user_id: str) -> None:
    db: Session = SessionLocal()
    try:
        row = db.get(ChatSession, user_id)
        if row:
            db.delete(row)
            db.commit()
    finally:
        db.close()
