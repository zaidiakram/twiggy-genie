"""Safety rules. They run in code, so no prompt or restaurant text can change them."""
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