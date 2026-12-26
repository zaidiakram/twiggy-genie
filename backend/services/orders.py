"""Preview, place, track and cancel. place_order only works with a confirmation id."""
import hashlib
import json
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from backend.guardrails import GuardrailError, block_reason
from backend.models import CartItem, Order, Preview, Restaurant, User, now
from backend.schemas import CartOut, OrderOut, PreviewOut
from backend.services.cart import cart_rows, view_cart

CONFIRMATION_MINUTES = 10

# Order simulator: status depends on seconds passed since the order was placed.
# Times are short on purpose, so the whole lifecycle can be seen in 6 minutes.
TIMELINE = [
    (0, "PLACED"),
    (30, "ACCEPTED"),
    (120, "PREPARING"),
    (240, "OUT_FOR_DELIVERY"),
    (360, "DELIVERED"),
]
CANCELLABLE = {"PLACED", "ACCEPTED"}


def as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def checked_cart(db: Session, user: User) -> CartOut:
    """The cart, after checking every safety rule again."""
    rows = cart_rows(db, user)
    if not rows:
        raise GuardrailError("The cart is empty")
    for _, dish in rows:
        reason = block_reason(user, dish)
        if reason:
            raise GuardrailError(f"Remove {dish.name}: it {reason}")
    restaurant = db.get(Restaurant, rows[0][1].restaurant_id)
    if not restaurant.is_open:
        raise GuardrailError("This restaurant is closed")
    if restaurant.city != user.city:
        raise GuardrailError("This restaurant does not deliver to your city")
    return view_cart(db, user)


def delivery_address(user: User) -> str:
    return user.address or f"{user.city} (city centre)"


def cart_hash(cart: CartOut, address: str) -> str:
    """Changes if any dish, quantity, price or the address changes."""
    data = [[line.dish_id, line.quantity, line.price] for line in cart.items]
    return hashlib.sha256(json.dumps([data, address]).encode()).hexdigest()


def preview_order(db: Session, user: User) -> PreviewOut:
    cart = checked_cart(db, user)
    address = delivery_address(user)
    preview = Preview(
        id=secrets.token_urlsafe(16),
        user_id=user.id,
        cart_hash=cart_hash(cart, address),
        total=cart.total,
        expires_at=now() + timedelta(minutes=CONFIRMATION_MINUTES),
    )
    db.add(preview)
    db.commit()
    return PreviewOut(
        confirmation_id=preview.id,
        restaurant_name=cart.restaurant_name,
        items=cart.items,
        total=cart.total,
        address=address,
        eta_minutes=cart.eta_minutes,
        expires_in_minutes=CONFIRMATION_MINUTES,
        needs_extra_confirmation=cart.needs_extra_confirmation,
        over_budget=bool(user.budget and cart.total > user.budget),
    )


def place_order(
    db: Session, user: User, confirmation_id: str, confirm_large_order: bool = False
) -> OrderOut:
    preview = db.get(Preview, confirmation_id)
    if preview is None or preview.user_id != user.id:
        raise GuardrailError("Invalid confirmation id. Call preview_order first.")
    if preview.used:
        raise GuardrailError("This confirmation id was already used")
    if as_utc(preview.expires_at) < now():
        raise GuardrailError("The confirmation id has expired. Preview again.")

    cart = checked_cart(db, user)
    address = delivery_address(user)
    if preview.cart_hash != cart_hash(cart, address):
        raise GuardrailError("The cart or address changed. Preview again.")
    if cart.needs_extra_confirmation and not confirm_large_order:
        raise GuardrailError(
            f"Total is Rs {cart.total}, above Rs 2000. Ask the user again, "
            "then send confirm_large_order=true."
        )

    # Mark as used in one step, so two requests cannot both place the order
    claimed = db.execute(
        update(Preview)
        .where(Preview.id == preview.id, Preview.used.is_(False))
        .values(used=True)
    )
    if claimed.rowcount != 1:
        raise GuardrailError("This confirmation id was already used")

    order = Order(
        user_id=user.id,
        restaurant_id=cart.restaurant_id,
        items=[line.model_dump() for line in cart.items],
        total=cart.total,
        address=address,
        eta_minutes=cart.eta_minutes,
    )
    db.add(order)
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return order_out(order)


def order_status(order: Order) -> str:
    if order.cancelled_at:
        return "CANCELLED"
    seconds = (now() - as_utc(order.created_at)).total_seconds()
    return [status for start, status in TIMELINE if seconds >= start or start == 0][-1]


def order_out(order: Order) -> OrderOut:
    return OrderOut(
        order_id=order.id,
        status=order_status(order),
        restaurant_id=order.restaurant_id,
        items=order.items,
        total=order.total,
        address=order.address,
        eta_minutes=order.eta_minutes,
    )


def find_order(db: Session, user: User, order_id: int | None = None) -> Order:
    """The given order, or the latest one. Only ever this user's orders."""
    sql = select(Order).where(Order.user_id == user.id)
    if order_id is not None:
        sql = sql.where(Order.id == order_id)
    order = db.scalars(sql.order_by(Order.id.desc()).limit(1)).first()
    if order is None:
        raise GuardrailError("Order not found")
    return order


def track_order(db: Session, user: User, order_id: int | None = None) -> OrderOut:
    return order_out(find_order(db, user, order_id))


def cancel_order(db: Session, user: User, order_id: int) -> OrderOut:
    order = find_order(db, user, order_id)
    status = order_status(order)
    if status not in CANCELLABLE:
        raise GuardrailError(f"Cannot cancel: the order is {status}")
    order.cancelled_at = now()
    db.commit()
    return order_out(order)