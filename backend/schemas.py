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