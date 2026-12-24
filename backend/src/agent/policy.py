"""Deterministic agent policy. These rules run in code, before and around the model, so the two behaviours
the brief cares most about (waiting for an explicit yes, asking at most one clarifying question) do not
depend on the model behaving."""
import re
from functools import lru_cache

from sqlalchemy import select

from src.database.database import SessionLocal
from src.models.models import Dish, Restaurant

_YES = re.compile(
    r"^\s*(yes|yeah|yep|yup|y|ok|okay|sure|confirm(ed)?|go ahead|do it|place( it| the order| order)?|order it|"
    r"proceed|haan|han|haa|ha|theek hai|thik hai|kar do|karo|done|please do|absolutely|looks good|sounds good|"
    r"perfect|correct|yes please)\b", re.I)
_NOT_PURE_YES = re.compile(r"\b(no|nahi|nahin|don'?t|dont|cancel|stop|wait|change|edit|swap|remove|but|instead|however|"
                           r"hold on|actually|make it|add|replace)\b", re.I)
_CANCEL_INTENT = re.compile(r"\b(cancel|nahi chahiye|abort|refund)\b", re.I)
_MODIFY = re.compile(r"^\s*(make it|change (it|that|this)|swap|replace|remove (it|that)|same again|one more|"
                     r"another one|double (it|that)|make that)\b", re.I)
_VAGUE = {"nice", "good", "anything", "whatever", "surprise", "tasty", "something", "hungry", "food", "eat",
          "yummy", "decent", "great", "best"}
_FILLER = set("""i me my we a an the order get want need give please some something anything for to of me us it
is am are be can could would you something nice good hungry food eat""".split())


def is_affirmative(text: str) -> bool:
    return bool(_YES.match(text or "")) and not _NOT_PURE_YES.search(text or "")


def is_cancel_intent(text: str) -> bool:
    return bool(_CANCEL_INTENT.search(text or ""))


@lru_cache
def food_words() -> frozenset[str]:
    db = SessionLocal()
    try:
        words: set[str] = set()
        for (n,) in db.execute(select(Dish.name).distinct()):
            words.update(re.findall(r"[a-z]{3,}", n.lower()))
        for n, c in db.execute(select(Restaurant.name, Restaurant.cuisine)):
            words.update(re.findall(r"[a-z]{3,}", f"{n} {c}".lower()))
        words.update(["veg", "vegetarian", "spicy", "jain", "dessert", "desserts", "lunch", "dinner", "breakfast",
                      "snack", "usual", "paneer", "chicken", "noodles", "rice", "curry"])
        return frozenset(words - _VAGUE - _FILLER)
    finally:
        db.close()


QUESTIONS = {
    "empty_modify": ("Your cart is empty right now, so I'm not sure what to change. What would you like to eat?",
                     "Abhi aapka cart khaali hai, toh main kya badlun? Aap kya khaana chahenge?"),
    "vague": ("Happy to help! What are you in the mood for: a cuisine, a dish, or a price range?",
              "Zaroor! Aapka mood kya hai: koi cuisine, koi dish, ya budget batayein?"),
}


def needs_clarification(text: str, *, cart_empty: bool, no_pending_preview: bool, previous_was_question: bool,
                        hinglish: bool) -> str | None:
    """One clarifying question, only when acting would be a guess. Never asks twice in a row."""
    if previous_was_question or not (cart_empty and no_pending_preview):
        return None
    t = (text or "").strip()
    if _MODIFY.match(t):
        return QUESTIONS["empty_modify"][1 if hinglish else 0]
    words = re.findall(r"[a-z0-9]+", t.lower())
    if not words or any(w.isdigit() for w in words) or "usual" in words or "yes" in words:
        return None
    if len(words) <= 6 and any(w in _VAGUE for w in words) and not any(w in food_words() for w in words):
        return QUESTIONS["vague"][1 if hinglish else 0]
    return None
