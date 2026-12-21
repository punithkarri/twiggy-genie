"""Pydantic v2 request/response schemas for REST API."""

from __future__ import annotations

from decimal import Decimal
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field

DietType = Literal["veg", "jain", "eggetarian", "nonveg"]


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=6, max_length=128)
    full_name: str = Field(default="Twiggy User", min_length=1, max_length=120)
    address: str = Field(default="", max_length=500)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    default_budget: Optional[Decimal] = Field(default=None, gt=0)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    address: Optional[str] = Field(default=None, max_length=500)
    city: Optional[str] = Field(default=None, min_length=2, max_length=80)
    lat: Optional[float] = Field(default=None, ge=-90, le=90)
    lng: Optional[float] = Field(default=None, ge=-180, le=180)
    diet: Optional[DietType] = None
    allergens: Optional[list[str]] = None
    default_budget: Optional[Decimal] = Field(default=None, gt=0)
    clear_budget: bool = False


class EvalTokenRequest(BaseModel):
    """Exact required contract for POST /api/eval/token."""

    model_config = ConfigDict(extra="ignore")

    diet: DietType = "veg"
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(default="Bengaluru", min_length=2, max_length=80)
    budget: Optional[Decimal] = Field(default=None, gt=0)


class EvalTokenResponse(BaseModel):
    token: str


class AddToCartRequest(BaseModel):
    dish_id: str = Field(min_length=1, max_length=32)
    quantity: int = Field(default=1, ge=1, le=50)
    replace_cart: bool = False


class UpdateCartItemRequest(BaseModel):
    quantity: int = Field(ge=0, le=50)


class SetBudgetRequest(BaseModel):
    budget: Optional[Decimal] = Field(default=None, gt=0)


class PreviewOrderRequest(BaseModel):
    active_budget: Optional[Decimal] = Field(default=None, gt=0)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(min_length=1, max_length=128)


class CancelOrderRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=300)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    conversation_id: Optional[str] = None
    # Explicit UI confirmation action (button click) for extra determinism
    ui_action: Optional[Literal["confirm_order", "confirm_high_value", "cancel_preview"]] = None
