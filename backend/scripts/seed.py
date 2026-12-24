"""Load the dataset into the configured database:  python scripts/seed.py [--force]"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.database.database import SessionLocal, engine  # noqa: E402
from src.database.seed import seed  # noqa: E402
from src.models.models import Base  # noqa: E402

if __name__ == "__main__":
    Base.metadata.create_all(engine)
    db = SessionLocal()
    try:
        print(seed(db, force="--force" in sys.argv))
    finally:
        db.close()
