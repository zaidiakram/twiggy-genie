from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]
Allergen = Literal["peanut", "tree_nut", "dairy", "gluten", "soy", "egg", "shellfish"]
City = Literal["Bengaluru", "Mumbai", "Delhi", "Hyderabad", "Chennai", "Pune"]


class Profile(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # can be built from a User row

    diet: Diet
    allergens: list[Allergen] = []
    city: City
    budget: int | None = Field(default=None, gt=0)
    address: str = Field(default="", max_length=300)


class SignupIn(Profile):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    address: str = Field(min_length=5, max_length=300)


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class TokenOut(BaseModel):
    token: str


class DishOut(BaseModel):
    dish_id: str
    name: str
    price: int
    veg_type: str
    jain_friendly: bool
    spice_level: int
    allergens: list[str]
    rating: float
    eta_minutes: int
    blocked_reason: str | None = None  # why this user cannot order it


class RestaurantOut(BaseModel):
    restaurant_id: str
    name: str
    cuisine: str
    rating: float
    is_open: bool
    open_hours: str
    dishes: list[DishOut]


class SearchOut(BaseModel):
    restaurants: list[RestaurantOut]


class CartLine(BaseModel):
    dish_id: str
    name: str
    price: int
    quantity: int
    line_total: int


class CartOut(BaseModel):
    restaurant_id: str | None
    restaurant_name: str | None
    items: list[CartLine]
    total: int
    eta_minutes: int | None
    needs_extra_confirmation: bool


class CartChange(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=-50, le=50)


class PreviewOut(BaseModel):
    confirmation_id: str
    restaurant_name: str
    items: list[CartLine]
    total: int
    address: str
    eta_minutes: int
    expires_in_minutes: int
    needs_extra_confirmation: bool
    over_budget: bool


class PlaceIn(BaseModel):
    confirmation_id: str
    confirm_large_order: bool = False


class OrderOut(BaseModel):
    order_id: int
    status: str
    restaurant_id: str
    items: list[CartLine]
    total: int
    address: str
    eta_minutes: int