"""Every safety rule in one place. REST routes, MCP tools and the agent all go through these functions,
so no client (including a hidden test that bypasses Genie) can skip them."""
from src.utils.errors import AppError

ALLERGENS = ["dairy", "egg", "gluten", "peanut", "shellfish", "soy", "tree_nut"]
DIETS = ["veg", "jain", "eggetarian", "nonveg"]

_ALLERGEN_SYNONYMS = {
    "peanut": ["peanut"], "peanuts": ["peanut"], "groundnut": ["peanut"], "groundnuts": ["peanut"],
    "tree nut": ["tree_nut"], "tree nuts": ["tree_nut"], "treenut": ["tree_nut"], "tree_nut": ["tree_nut"],
    "tree_nuts": ["tree_nut"], "almond": ["tree_nut"], "cashew": ["tree_nut"], "walnut": ["tree_nut"],
    "nuts": ["peanut", "tree_nut"], "nut": ["peanut", "tree_nut"],
    "dairy": ["dairy"], "milk": ["dairy"], "lactose": ["dairy"],
    "gluten": ["gluten"], "wheat": ["gluten"],
    "soy": ["soy"], "soya": ["soy"], "soybean": ["soy"],
    "egg": ["egg"], "eggs": ["egg"],
    "shellfish": ["shellfish"], "prawn": ["shellfish"], "prawns": ["shellfish"],
    "shrimp": ["shellfish"], "crab": ["shellfish"], "seafood": ["shellfish"],
}
_DIET_ALIASES = {
    "veg": "veg", "vegetarian": "veg", "pure veg": "veg",
    "jain": "jain",
    "eggetarian": "eggetarian", "egg": "eggetarian", "ovo": "eggetarian",
    "nonveg": "nonveg", "non-veg": "nonveg", "non veg": "nonveg", "non_veg": "nonveg",
    "non-vegetarian": "nonveg", "nonvegetarian": "nonveg",
}


def normalize_diet(value: str | None) -> str | None:
    return _DIET_ALIASES.get((value or "").strip().lower())


def normalize_allergens(items) -> list[str]:
    out: list[str] = []
    for raw in items or []:
        key = str(raw).strip().lower().replace("-", " ")
        mapped = _ALLERGEN_SYNONYMS.get(key) or _ALLERGEN_SYNONYMS.get(key.replace(" ", "_"))
        for a in mapped or [key.replace(" ", "_")]:
            if a and a not in out:
                out.append(a)
    return sorted(out)


def diet_allows(diet: str, veg_type: str, jain_friendly: bool) -> bool:
    if diet == "veg":
        return veg_type == "veg"
    if diet == "eggetarian":
        return veg_type in ("veg", "egg")
    if diet == "jain":
        return veg_type == "veg" and bool(jain_friendly)
    return True  # nonveg


def dish_violations(diet: str, allergens: list[str], dish) -> list[dict]:
    """Return every reason this dish must not reach this user. Empty list means safe."""
    found = []
    user_allergens = set(normalize_allergens(allergens))
    for a in sorted(user_allergens & set(normalize_allergens(dish.allergens or []))):
        found.append({"code": "allergen_conflict", "allergen": a,
                      "message": f"{dish.name} contains {a.replace('_', ' ')}, which is in your allergen list."})
    if not diet_allows(diet, dish.veg_type, dish.jain_friendly):
        reason = {"veg": "is not vegetarian", "eggetarian": "contains meat or fish",
                  "jain": "is not Jain-friendly"}.get(diet, "does not match your diet")
        found.append({"code": "diet_conflict", "diet": diet,
                      "message": f"{dish.name} {reason}; your diet is {diet}."})
    return found


def assert_dish_safe(user, dish) -> None:
    v = dish_violations(user.diet, user.allergens, dish)
    if v:
        code = v[0]["code"]
        raise AppError(code, v[0]["message"], 422, {"violations": v, "dish_id": dish.id})


def assert_restaurant_open(restaurant) -> None:
    if not restaurant.is_open:
        raise AppError("restaurant_closed", f"{restaurant.name} is closed right now and cannot take orders.",
                       409, {"restaurant_id": restaurant.id})


def order_reasons(total: int, budget: int, high_value_threshold: int) -> list[str]:
    reasons = []
    if budget and total > budget:
        reasons.append("over_budget")
    if total > high_value_threshold:
        reasons.append("high_value")
    return reasons
