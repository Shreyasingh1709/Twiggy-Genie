from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class ProfileFields(BaseModel):
    city: str = Field(min_length=1)
    address: str | None = None
    diet: Diet | None = None
    allergens: list[str] | None = None
    budget: float | None = Field(
        default=None, ge=0, allow_inf_nan=False
    )

    @field_validator("city")
    @classmethod
    def clean_city(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("City cannot be blank")
        return value

    @field_validator("diet", mode="before")
    @classmethod
    def clean_diet(cls, value):
        if value is None:
            return None
        return value.strip().lower() if isinstance(value, str) else value

    @field_validator("allergens")
    @classmethod
    def clean_allergens(cls, values: list[str] | None) -> list[str] | None:
        if values is None:
            return None
        return sorted({v.strip().lower() for v in values if v.strip()})


class UserSignup(ProfileFields):
    email: EmailStr
    password: str = Field(min_length=8)


class UserProfileUpdate(ProfileFields):
    # Diet and allergens are optional so profile edits preserve existing DB values.
    city: str = Field(min_length=1)
    address: str | None = None
    diet: Diet | None = None
    allergens: list[str] | None = None
    budget: float | None = Field(default=None, ge=0, allow_inf_nan=False)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class CartItemCreate(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


class OrderPlaceRequest(BaseModel):
    confirmation_id: str
    high_value_confirmed_total: float | None = Field(
        default=None,
        ge=0,
        allow_inf_nan=False,
    )