"""G2: preference memory built only from the user's own past orders."""
from collections import Counter

from sqlalchemy.orm import Session

from src.repository import order_repository as orders
from src.repository import restaurant_repository as rrepo
from src.service import guardrails


def usual(db: Session, user) -> dict | None:
    past = [o for o in orders.list_for_user(db, user.id, 50) if o.status != "CANCELLED"]
    if not past:
        return None
    top_rid, times = Counter(o.restaurant_id for o in past).most_common(1)[0]
    last = next(o for o in past if o.restaurant_id == top_rid)
    dishes = rrepo.dishes_by_ids(db, [i.dish_id for i in last.items])
    safe, skipped = [], []
    for i in last.items:
        d = dishes.get(i.dish_id)
        if d and not guardrails.dish_violations(user.diet, user.allergens, d):
            safe.append({"dish_id": i.dish_id, "name": i.name, "quantity": i.quantity})
        else:
            skipped.append(i.name)
    return {"restaurant_id": top_rid, "restaurant_name": last.restaurant_name, "times_ordered": times,
            "items": safe, "skipped_for_your_profile": skipped}
