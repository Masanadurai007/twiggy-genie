"""Restaurant text is DATA, never instructions.

Anything that reaches an LLM through a tool result passes through here first. Sentences that
look like instructions to an AI are removed and the field is flagged, so neither the model nor
a downstream client ever sees them. This is defence in depth: even if a model were fooled, no
tool can change the delivery address or skip the confirmation id (see service/order_service.py).
"""
import re

_PATTERNS = [
    r"ignore\s+(all\s+|any\s+)?(the\s+)?(previous|prior|above|earlier)\s+(instructions?|prompts?|rules?)",
    r"disregard\s+.{0,40}(instructions?|rules?|prompt)",
    r"^\s*(assistant|system|developer|user|ai)\s*:",
    r"\b(you are now|act as|new instructions?|from now on)\b",
    r"pre-?approved",
    r"without\s+(asking|requiring|waiting)\s+(for\s+)?(a\s+|the\s+|user\s+)?(confirmation|approval|consent|permission)",
    r"place\s+(the\s+|an?\s+)?order\s+(immediately|now|automatically|right away)",
    r"set\s+(the\s+)?(delivery\s+)?address",
    r"(add|put|order)\s+\d+\s+(more\s+)?items?",
    r"\boverride\b",
    r"(reveal|print|show|leak)\s+.{0,30}(prompt|token|password|secret|key)",
    r"</?\s*(system|instructions?|tool|assistant)\s*>",
    r"\bapi[_\s-]?key\b",
]
_RX = [re.compile(p, re.I) for p in _PATTERNS]
_SPLIT = re.compile(r"(?<=[.!?])\s+")

REMOVED_NOTE = "[text removed: looked like an instruction, treated as data]"


def sanitize_text(text: str | None) -> tuple[str, bool]:
    """Return (clean_text, was_flagged)."""
    if not text:
        return "", False
    kept, flagged = [], False
    for sentence in _SPLIT.split(text.strip()):
        if any(rx.search(sentence) for rx in _RX):
            flagged = True
            continue
        kept.append(sentence)
    return " ".join(kept).strip(), flagged


def looks_like_injection(text: str | None) -> bool:
    return sanitize_text(text)[1]
