"""Safety rules. They run in code, so no prompt or restaurant text can change them."""
import re

from backend.models import Dish, User

EXTRA_CONFIRMATION_ABOVE = 2000  # rupees
MAX_QUANTITY = 50


class GuardrailError(ValueError):
    """The action is not allowed. The message is safe to show to the user."""


def block_reason(user: User, dish: Dish, extra_allergens: list[str] | None = None) -> str | None:
    """Why this user must not get this dish, or None if it is fine."""
    avoid = set(user.allergens) | set(extra_allergens or [])
    found = sorted(avoid & set(dish.allergens))
    if found:
        return "contains " + ", ".join(found)
    if user.diet == "veg" and dish.veg_type != "veg":
        return "not vegetarian"
    if user.diet == "jain" and not (dish.veg_type == "veg" and dish.jain_friendly):
        return "not Jain friendly"
    if user.diet == "eggetarian" and dish.veg_type == "nonveg":
        return "non-vegetarian"
    return None


def needs_extra_confirmation(total: int) -> bool:
    return total > EXTRA_CONFIRMATION_ABOVE


# What the user says in the chat is also checked in code, not left to the model
ALLERGEN_WORDS = {
    "peanut": r"(peanuts?|groundnuts?|nuts?)",
    "tree_nut": r"(tree[ _-]?nuts?|cashews?|almonds?|nuts?)",
    "dairy": r"(dairy|milk|lactose)",
    "gluten": r"(gluten|wheat)",
    "soy": r"(soy|soya)",
    "egg": r"(eggs?)",
    "shellfish": r"(shellfish|prawns?|shrimps?)",
}
YES = re.compile(
    r"(yes|yeah|yep|yup|sure|ok|okay|confirm|confirmed|go ahead|place (it|the order|order))"
    r"([ ,]+(please|confirm|go ahead|place (it|the order|order)))*[ .!]*"
)


def allergens_mentioned(texts: list[str]) -> list[str]:
    """Allergens the user ruled out, e.g. 'no peanuts', 'soy free', 'allergic to milk'."""
    found = set()
    for text in (t.lower() for t in texts):
        for allergen, word in ALLERGEN_WORDS.items():
            ruled_out = re.search(rf"\b(no|without|avoid)\s+{word}\b|\b{word}[ -]free\b", text)
            allergic = "allerg" in text and re.search(rf"\b{word}\b", text)
            if ruled_out or allergic:
                found.add(allergen)
    return sorted(found)


def wants_veg(texts: list[str]) -> bool:
    return any(re.search(r"\b(vegetarian|i am veg|i'm veg|pure veg)\b", t.lower()) for t in texts)


def price_limit(texts: list[str]) -> int | None:
    """The latest 'under 300' style limit. '30 minutes' is not a price."""
    for text in reversed(texts):
        match = re.search(
            r"\b(?:under|below|within|less than)\s*(?:\u20b9|rs\.?|inr)?\s*(\d+)\b(?!\s*min)",
            text.lower(),
        )
        if match:
            return int(match.group(1))
    return None


def is_yes(text: str) -> bool:
    """Only a plain yes counts. 'yes but make it two' is a change, not a confirmation."""
    return bool(YES.fullmatch(text.strip().lower()))