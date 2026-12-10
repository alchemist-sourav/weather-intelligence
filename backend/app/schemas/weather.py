from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field, field_validator, ConfigDict


class WeatherCreate(BaseModel):
    city: str = Field(..., description="City name")
    country: str = Field(default="", description="Country code or name")

    @field_validator("city")
    @classmethod
    def city_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("City name cannot be empty or whitespace-only")
        if len(v.strip()) > 100:
            raise ValueError("City name is too long")
        return v.strip()


class WeatherResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    city: str
    country: str
    latitude: float
    longitude: float
    temperature: float
    feels_like: float
    humidity: int
    wind_speed: float
    weather_code: int
    weather_description: str
    pressure: Optional[float] = None
    air_quality: Optional[str] = None
    raw_api_response: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime


class WeatherListResponse(BaseModel):
    items: List[WeatherResponse]
    total: int
    page: int
    per_page: int
    total_pages: int


class LocationSearchRequest(BaseModel):
    city: str = Field(..., description="City name to search")

    @field_validator("city")
    @classmethod
    def city_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("City name cannot be empty or whitespace-only")
        if len(v.strip()) > 100:
            raise ValueError("City name is too long")
        return v.strip()


class GeocodeResult(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    latitude: float
    longitude: float
    country: str
    region: str = ""
    city: str = ""


class APIErrorResponse(BaseModel):
    detail: str


class HealthCheck(BaseModel):
    status: str
    timestamp: datetime
    database: str