"""Bonus: time-of-day suggestions (India Standard Time)."""
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from src.service import search_service

IST = timezone(timedelta(hours=5, minutes=30))
SLOTS = [  # (start hour, slot, greeting, cuisines to look at)
    (5, "breakfast", "Good morning. Something light to start the day?", ["South Indian", "Healthy"]),
    (11, "lunch", "Lunch time. Hungry?", ["North Indian", "Biryani", "South Indian"]),
    (15, "snack", "Evening cravings?", ["Street Food", "Desserts", "Chinese"]),
    (19, "dinner", "Dinner sorted in a few taps.", ["North Indian", "Chinese", "Biryani", "Seafood"]),
    (23, "late night", "Late night hunger.", ["Street Food", "Desserts"]),
]


def suggest(db: Session, user, now: datetime | None = None) -> dict:
    now = (now or datetime.now(IST)).astimezone(IST)
    h = now.hour
    slot = SLOTS[-1] if (h >= 23 or h < 5) else [s for s in SLOTS if s[0] <= h][-1]
    picks = []
    for cuisine in slot[3]:
        for r in search_service.search(db, user, search_service.Filters(cuisine=cuisine, limit=1)):
            if r["matching_dishes"]:
                picks.append({"restaurant_id": r["id"], "restaurant_name": r["name"], "cuisine": cuisine,
                              "dish": r["matching_dishes"][0]})
        if len(picks) >= 3:
            break
    return {"slot": slot[1], "greeting": slot[2], "picks": picks}
