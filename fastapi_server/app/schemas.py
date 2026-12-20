"""Request bodies. Pydantic rejects bad input with HTTP 422 before any SQL runs."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, EmailStr, Field, model_validator


class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=50)
    email: EmailStr
    password: str = Field(min_length=8, max_length=64)
    role: Literal["user", "driver"] = "user"
    plate_number: Optional[str] = Field(default=None, max_length=20)
    vehicle_type: Optional[str] = Field(default=None, max_length=30)

    @model_validator(mode="after")
    def driver_needs_plate(self):
        if self.role == "driver" and not self.plate_number:
            raise ValueError("plate_number is required for a driver")
        return self


class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=64)


class ProfileIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=50)


class RideRequestIn(BaseModel):
    terminal_id: int = Field(ge=1)


class QueueJoinIn(BaseModel):
    terminal_id: int = Field(ge=1)


class PredictionIn(BaseModel):
    terminal_id: int = Field(ge=1)
    predicted_for: datetime
    predicted_demand: int = Field(ge=0)
    model_version: str = Field(min_length=1, max_length=30)
