from sqlalchemy import Column, Float, String, DateTime, JSON, Integer, Index
from sqlalchemy.sql import func

from app.core.database import Base


class WeatherRecord(Base):
    __tablename__ = "weather_records"

    id = Column(Integer, primary_key=True, index=True)
    city = Column(String, index=True, nullable=False)
    country = Column(String, nullable=False, default="")
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    temperature = Column(Float, nullable=False)
    feels_like = Column(Float, nullable=False)
    humidity = Column(Integer, nullable=False)
    wind_speed = Column(Float, nullable=False)
    weather_code = Column(Integer, nullable=False)
    weather_description = Column(String, nullable=False)
    pressure = Column(Float, nullable=True)
    air_quality = Column(String, nullable=True)
    raw_api_response = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    __table_args__ = (
        Index("ix_weather_city_country", "city", "country"),
        Index("ix_weather_created_at", "created_at"),
    )

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "city": self.city,
            "country": self.country,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "temperature": self.temperature,
            "feels_like": self.feels_like,
            "humidity": self.humidity,
            "wind_speed": self.wind_speed,
            "weather_code": self.weather_code,
            "weather_description": self.weather_description,
            "pressure": self.pressure,
            "air_quality": self.air_quality,
            "raw_api_response": self.raw_api_response,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }