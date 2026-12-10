from typing import Any, Dict

import httpx

from app.core.config import settings


GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

GEOCODE_TIMEOUT = settings.GEOCODE_TIMEOUT if hasattr(settings, "GEOCODE_TIMEOUT") else 10.0
FORECAST_TIMEOUT = settings.FORECAST_TIMEOUT if hasattr(settings, "FORECAST_TIMEOUT") else 15.0

HTTP_HEADERS = {"Accept": "application/json"}


class WeatherServiceError(Exception):
    """Custom exception for weather service errors."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


async def geocode_city(city: str) -> Dict[str, Any]:
    """Resolve a city name to coordinates using Open-Meteo Geocoding API."""
    params = {
        "name": city.strip(),
        "count": 1,
        "language": "en",
        "format": "json",
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                GEOCODE_URL, params=params, timeout=GEOCODE_TIMEOUT, headers=HTTP_HEADERS
            )
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise WeatherServiceError(detail="Geocoding service unavailable", status_code=502) from exc
        except httpx.RequestError as exc:
            raise WeatherServiceError(detail="Geocoding service unavailable", status_code=502) from exc

    data = response.json()

    if not data.get("results"):
        raise WeatherServiceError(detail=f"Location '{city}' not found", status_code=400)

    result = data["results"][0]
    return {
        "name": result.get("name", city),
        "latitude": float(result.get("latitude", 0)),
        "longitude": float(result.get("longitude", 0)),
        "country": result.get("country", ""),
        "region": result.get("region", ""),
    }


async def get_weather_by_coordinates(
    latitude: float, longitude: float, city: str
) -> Dict[str, Any]:
    """Retrieve current weather and forecast from Open-Meteo using coordinates."""
    params = {
        "latitude": latitude,
        "longitude": longitude,
        "current_weather": "true",
        "hourly": "temperature_2m,weathercode,wind_speed_2m,relativehumidity_2m,pressure_msl",
        "daily": "weathercode,temperature_2m_max,temperature_2m_min,sunrise,sunset",
        "timezone": "auto",
    }

    async with httpx.AsyncClient() as client:
        try:
            response = await client.get(
                FORECAST_URL, params=params, timeout=FORECAST_TIMEOUT, headers=HTTP_HEADERS
            )
            if response.status_code != 200:
                raise WeatherServiceError(detail="Weather service temporarily unavailable", status_code=502)
            response.raise_for_status()
        except httpx.HTTPStatusError as exc:
            raise WeatherServiceError(detail="Weather service temporarily unavailable", status_code=502) from exc
        except httpx.RequestError as exc:
            raise WeatherServiceError(detail="Weather service temporarily unavailable", status_code=502) from exc

    data = response.json()
    return normalize_weather_data(data, city)


def normalize_weather_data(api_data: Dict[str, Any], city: str) -> Dict[str, Any]:
    """Normalize Open-Meteo API response into a structured format."""
    current = api_data.get("current_weather", {})
    hourly = api_data.get("hourly", {})
    weather_code = current.get("weathercode", 0)

    weather_codes_map = {
        0: "Clear sky",
        1: "Mainly clear",
        2: "Partly cloudy",
        3: "Overcast",
        45: "Fog",
        48: "Fog",
        51: "Light drizzle",
        53: "Moderate drizzle",
        55: "Dense drizzle",
        56: "Light freezing drizzle",
        57: "Dense freezing drizzle",
        61: "Slight rain",
        63: "Moderate rain",
        65: "Heavy rain",
        66: "Light freezing rain",
        67: "Heavy freezing rain",
        71: "Light snow fall",
        73: "Moderate snow fall",
        75: "Heavy snow fall",
        77: "Snow grains",
        80: "Slight rain showers",
        81: "Moderate rain showers",
        82: "Violent rain showers",
        85: "Slight snow showers",
        86: "Heavy snow showers",
        95: "Thunderstorm",
        96: "Thunderstorm with slight hail",
        99: "Thunderstorm with heavy hail",
    }

    description = weather_codes_map.get(weather_code, "Unknown")

    temperature = current.get("temperature", 0.0)
    feels_like = temperature
    humidity_list = hourly.get("relativehumidity_2m", [])
    humidity = int(humidity_list[-1]) if humidity_list else 0
    wind_speed = current.get("windspeed", 0.0)
    pressure_list = hourly.get("pressure_msl", [])
    pressure = float(pressure_list[-1]) if pressure_list else None

    return {
        "city": city,
        "latitude": float(api_data.get("latitude", 0.0)),
        "longitude": float(api_data.get("longitude", 0.0)),
        "temperature": float(temperature),
        "feels_like": float(feels_like),
        "humidity": humidity,
        "wind_speed": float(wind_speed),
        "weather_code": int(weather_code),
        "weather_description": description,
        "pressure": pressure,
        "raw_api_response": api_data,
    }