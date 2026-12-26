from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.auth import current_user, get_db
from backend.models import User
from backend.schemas import (
    Allergen,
    CartChange,
    CartOut,
    OrderOut,
    PlaceIn,
    PreviewOut,
    RestaurantOut,
    SearchOut,
)
from backend.services import cart, orders, search

router = APIRouter(prefix="/api")


@router.get("/restaurants", response_model=SearchOut)
def restaurants(
    query: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = Query(None, gt=0),
    min_rating: float | None = None,
    max_eta_minutes: int | None = Query(None, gt=0),
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[Allergen] = Query(default=[]),
    limit: int = 5,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    return search.search_restaurants(
        db, user, query, cuisine, veg_only, max_price, min_rating,
        max_eta_minutes, min_spice, max_spice, exclude_allergens, limit,
    )


@router.get("/restaurants/{restaurant_id}/menu", response_model=RestaurantOut)
def menu(restaurant_id: str, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return search.get_menu(db, user, restaurant_id)


@router.get("/cart", response_model=CartOut)
def view_cart(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return cart.view_cart(db, user)


@router.post("/cart/items", response_model=CartOut)
def change_cart(
    data: CartChange, user: User = Depends(current_user), db: Session = Depends(get_db)
):
    return cart.change_cart(db, user, data.dish_id, data.quantity)


@router.post("/orders/preview", response_model=PreviewOut)
def preview(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.preview_order(db, user)


@router.post("/orders", response_model=OrderOut)
def place(data: PlaceIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.place_order(db, user, data.confirmation_id, data.confirm_large_order)


# "latest" must stay above "{order_id}"
@router.get("/orders/latest", response_model=OrderOut)
def latest(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.track_order(db, user)


@router.get("/orders/{order_id}", response_model=OrderOut)
def track(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.track_order(db, user, order_id)


@router.post("/orders/{order_id}/cancel", response_model=OrderOut)
def cancel(order_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return orders.cancel_order(db, user, order_id)