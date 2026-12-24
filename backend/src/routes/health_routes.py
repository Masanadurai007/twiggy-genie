import json
from pathlib import Path

from fastapi import APIRouter
from sqlalchemy import text

from src.config import REPO_ROOT
from src.database.database import SessionLocal

router = APIRouter(tags=["health"])


@router.get("/health")
@router.get("/api/health")
def health():
    db = SessionLocal()
    try:
        db.execute(text("select 1"))
        return {"status": "ok"}
    finally:
        db.close()


@router.get("/api/evals/latest")
def latest_evals():
    p = Path(REPO_ROOT) / "evals" / "results" / "latest.json"
    if not p.exists():
        return {"available": False}
    return {"available": True, **json.loads(p.read_text(encoding="utf-8"))}
