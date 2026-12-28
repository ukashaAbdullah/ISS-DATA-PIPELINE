import math
from typing import Literal
from pydantic import BaseModel, Field, field_validator


class Position(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)

    @field_validator("latitude", "longitude", mode="before")
    @classmethod
    def to_finite_float(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not a valid coordinate")
        val = float(v)
        if not math.isfinite(val):
            raise ValueError("Coordinate must be a finite number")
        return val


class ISSResponse(BaseModel):
    message: Literal["success"]
    timestamp: int = Field(..., gt=0)
    iss_position: Position

    @field_validator("timestamp", mode="before")
    @classmethod
    def reject_bool_ts(cls, v):
        if isinstance(v, bool):
            raise ValueError("Boolean is not a valid timestamp")
        return v


class Astronaut(BaseModel):
    name: str = Field(..., min_length=1)
    craft: str = Field(..., min_length=1)

    @field_validator("name", "craft", mode="before")
    @classmethod
    def clean_text(cls, v):
        if not isinstance(v, str):
            raise ValueError("Value must be a string")
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Text field cannot be empty")
        return cleaned


class AstrosResponse(BaseModel):
    message: Literal["success"]
    number: int = Field(..., ge=0)
    people: list[Astronaut]
