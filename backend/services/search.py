from math import asin, cos, radians, sin, sqrt

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.guardrails import GuardrailError, block_reason
from backend.models import Dish, Restaurant, User
from backend.schemas import DishOut, RestaurantOut, SearchOut

MINUTES_PER_KM = 3  # our assumption: a rider averages 20 km/h


def distance_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Straight-line distance on the globe (haversine formula)."""
    a = (
        sin(radians(lat2 - lat1) / 2) ** 2
        + cos(radians(lat1)) * cos(radians(lat2)) * sin(radians(lng2 - lng1) / 2) ** 2
    )
    return 2 * 6371 * asin(sqrt(a))


def eta_minutes(user: User, restaurant: Restaurant, prep_minutes: int) -> int:
    km = distance_km(user.lat, user.lng, restaurant.lat, restaurant.lng)
    return prep_minutes + round(km * MINUTES_PER_KM)


def dish_out(user: User, restaurant: Restaurant, dish: Dish, extra=None) -> DishOut:
    return DishOut(
        dish_id=dish.id,
        name=dish.name,
        price=dish.price,
        veg_type=dish.veg_type,
        jain_friendly=dish.jain_friendly,
        spice_level=dish.spice_level,
        allergens=dish.allergens,
        rating=dish.rating,
        eta_minutes=eta_minutes(user, restaurant, dish.prep_minutes),
        blocked_reason=block_reason(user, dish, extra),
    )


def restaurant_out(restaurant: Restaurant, dishes: list[DishOut]) -> RestaurantOut:
    # The description is left out on purpose: it can contain prompt injections
    return RestaurantOut(
        restaurant_id=restaurant.id,
        name=restaurant.name,
        cuisine=restaurant.cuisine,
        rating=restaurant.rating,
        is_open=restaurant.is_open,
        open_hours=restaurant.open_hours,
        dishes=dishes,
    )


def search_restaurants(
    db: Session,
    user: User,
    query: str | None = None,
    cuisine: str | None = None,
    veg_only: bool = False,
    max_price: int | None = None,
    min_rating: float | None = None,
    max_eta_minutes: int | None = None,
    min_spice: int | None = None,
    max_spice: int | None = None,
    exclude_allergens: list[str] | None = None,
    limit: int = 5,
) -> SearchOut:
    """Open restaurants in the user's city, each with up to 3 dishes the user may eat."""
    price_limit = max_price or user.budget

    sql = (
        select(Restaurant, Dish)
        .join(Dish, Dish.restaurant_id == Restaurant.id)
        .where(Restaurant.city == user.city, Restaurant.is_open.is_(True))
    )
    if query:
        sql = sql.where(or_(Dish.name.icontains(query, autoescape=True), Restaurant.name.icontains(query, autoescape=True)))
    if cuisine:
        sql = sql.where(Restaurant.cuisine.ilike(cuisine))
    if veg_only:
        sql = sql.where(Dish.veg_type == "veg")
    if price_limit:
        sql = sql.where(Dish.price <= price_limit)
    if min_rating:
        sql = sql.where(Restaurant.rating >= min_rating)
    if min_spice is not None:
        sql = sql.where(Dish.spice_level >= min_spice)
    if max_spice is not None:
        sql = sql.where(Dish.spice_level <= max_spice)

    found: dict[str, tuple[Restaurant, list[DishOut]]] = {}
    for restaurant, dish in db.execute(sql.order_by(Dish.rating.desc(), Dish.id)):
        item = dish_out(user, restaurant, dish, exclude_allergens)
        if item.blocked_reason:
            continue
        if max_eta_minutes and item.eta_minutes > max_eta_minutes:
            continue
        dishes = found.setdefault(restaurant.id, (restaurant, []))[1]
        if len(dishes) < 3:
            dishes.append(item)

    best = sorted(found.values(), key=lambda pair: -pair[0].rating)[: max(1, min(limit, 10))]
    return SearchOut(restaurants=[restaurant_out(r, d) for r, d in best])


def get_menu(db: Session, user: User, restaurant_id: str) -> RestaurantOut:
    restaurant = db.get(Restaurant, restaurant_id)
    if restaurant is None:
        raise GuardrailError("Restaurant not found")
    sql = select(Dish).where(Dish.restaurant_id == restaurant_id).order_by(Dish.id)
    return restaurant_out(restaurant, [dish_out(user, restaurant, d) for d in db.scalars(sql)])