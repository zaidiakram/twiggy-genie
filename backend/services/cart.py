from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.guardrails import (
    MAX_QUANTITY,
    GuardrailError,
    block_reason,
    needs_extra_confirmation,
)
from backend.models import CartItem, Dish, Restaurant, User
from backend.schemas import CartLine, CartOut
from backend.services.search import eta_minutes


def cart_rows(db: Session, user: User) -> list[tuple[CartItem, Dish]]:
    sql = (
        select(CartItem, Dish)
        .join(Dish, Dish.id == CartItem.dish_id)
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    )
    return [tuple(row) for row in db.execute(sql)]


def view_cart(db: Session, user: User) -> CartOut:
    rows = cart_rows(db, user)
    lines = [
        CartLine(
            dish_id=dish.id,
            name=dish.name,
            price=dish.price,
            quantity=item.quantity,
            line_total=dish.price * item.quantity,
        )
        for item, dish in rows
    ]
    total = sum(line.line_total for line in lines)
    restaurant = db.get(Restaurant, rows[0][1].restaurant_id) if rows else None
    eta = None
    if restaurant:
        eta = eta_minutes(user, restaurant, max(dish.prep_minutes for _, dish in rows))
    return CartOut(
        restaurant_id=restaurant.id if restaurant else None,
        restaurant_name=restaurant.name if restaurant else None,
        items=lines,
        total=total,
        eta_minutes=eta,
        needs_extra_confirmation=needs_extra_confirmation(total),
    )


def change_cart(
    db: Session,
    user: User,
    dish_id: str,
    quantity: int = 1,
    exclude_allergens: list[str] | None = None,
) -> CartOut:
    """A positive quantity adds. A negative quantity removes."""
    dish = db.get(Dish, dish_id)
    if dish is None:
        raise GuardrailError("Dish not found")
    rows = cart_rows(db, user)
    item = next((i for i, d in rows if d.id == dish_id), None)
    new_quantity = (item.quantity if item else 0) + quantity

    if quantity > 0:  # removing is always allowed, adding is checked
        restaurant = db.get(Restaurant, dish.restaurant_id)
        if restaurant.city != user.city:
            raise GuardrailError("This restaurant does not deliver to your city")
        if not restaurant.is_open:
            raise GuardrailError("This restaurant is closed")
        reason = block_reason(user, dish, exclude_allergens)
        if reason:
            raise GuardrailError(f"Not added: {dish.name} {reason}")
        if any(d.restaurant_id != dish.restaurant_id for _, d in rows):
            raise GuardrailError(
                "The cart has dishes from another restaurant. Remove them first."
            )
        if new_quantity > MAX_QUANTITY:
            raise GuardrailError(f"Maximum {MAX_QUANTITY} of one dish")

    if item is None:
        if quantity <= 0:
            raise GuardrailError("This dish is not in the cart")
        db.add(CartItem(user_id=user.id, dish_id=dish_id, quantity=new_quantity))
    elif new_quantity <= 0:
        db.delete(item)
    else:
        item.quantity = new_quantity
    db.commit()
    return view_cart(db, user)