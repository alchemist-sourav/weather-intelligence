import math
import re
from typing import Any, Dict, List, Optional, Set

import httpx

from app.core.config import settings


GEOCODE_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

GEOCODE_TIMEOUT = settings.GEOCODE_TIMEOUT if hasattr(settings, "GEOCODE_TIMEOUT") else 10.0
FORECAST_TIMEOUT = settings.FORECAST_TIMEOUT if hasattr(settings, "FORECAST_TIMEOUT") else 15.0

HTTP_HEADERS = {"Accept": "application/json"}

# Two results within this many degrees of latitude/longitude (~55 km) and sharing
# name + country are treated as the same geographic entity.
COORD_TOLERANCE_DEG = 0.5

# Indian states/territories used to detect an explicit India hint.
INDIAN_STATES: Set[str] = {
    "andhra pradesh",
    "arunachal pradesh",
    "assam",
    "bihar",
    "chhattisgarh",
    "delhi",
    "goa",
    "gujarat",
    "haryana",
    "himachal pradesh",
    "jharkhand",
    "karnataka",
    "kerala",
    "madhya pradesh",
    "maharashtra",
    "manipur",
    "meghalaya",
    "mizoram",
    "nagaland",
    "odisha",
    "punjab",
    "rajasthan",
    "sikkim",
    "tamil nadu",
    "telangana",
    "tripura",
    "uttar pradesh",
    "uttarakhand",
    "west bengal",
    "ladakh",
    "jammu and kashmir",
    "lakshadweep",
    "puducherry",
    "chandigarh",
    "andaman and nicobar islands",
    "dadra and nagar haveli and daman and diu",
}


class WeatherServiceError(Exception):
    """Custom exception for weather service errors."""

    def __init__(self, detail: str, status_code: int = 502):
        self.detail = detail
        self.status_code = status_code
        super().__init__(detail)


def _norm(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"\s+", " ", str(value).strip().lower())


def _clean_name(value: str) -> str:
    value = _norm(value)
    value = re.sub(r"[,\.\-;/]+", " ", value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def _is_india_hint(hint: str) -> bool:
    return hint in {"india", "bharat"} or hint in INDIAN_STATES


def _same_country(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """True if two geocoding results refer to the same country.

    Compares ISO country codes and country names, tolerating cases where one
    result supplies a code and the other supplies a name.
    """
    a_code = _norm(a.get("country_code", ""))
    a_name = _norm(a.get("country", ""))
    b_code = _norm(b.get("country_code", ""))
    b_name = _norm(b.get("country", ""))
    if a_code and b_code and a_code == b_code:
        return True
    if a_name and b_name and a_name == b_name:
        return True
    if a_code and b_name and a_code == b_name:
        return True
    if b_code and a_name and b_code == a_name:
        return True
    return False


def _coord_close(a: tuple, b: tuple) -> bool:
    return math.hypot(a[0] - b[0], a[1] - b[1]) <= COORD_TOLERANCE_DEG


def _more_informative(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    """Prefer the result carrying more geographic context."""
    a_score = bool(a.get("admin1")) + bool(a.get("feature_type")) + bool(a.get("region"))
    b_score = bool(b.get("admin1")) + bool(b.get("feature_type")) + bool(b.get("region"))
    if a_score != b_score:
        return a_score > b_score
    return (a.get("population") or 0) >= (b.get("population") or 0)


def _location_label(raw: Dict[str, Any]) -> str:
    name = raw.get("name", "")
    country = raw.get("country", "")
    region = raw.get("admin1") or raw.get("region") or ""
    feature = raw.get("feature_type", "")
    parts = [f"{name}, {country}"]
    if region:
        parts.append(f"({region})")
    if feature:
        parts.append(f"[{feature}]")
    return " ".join(parts)


def _matches_hint(result: Dict[str, Any], country_hint: Optional[str], region_hint: Optional[str]) -> bool:
    country = _norm(result.get("country", ""))
    code = _norm(result.get("country_code", ""))
    admin1 = _norm(result.get("admin1", ""))
    admin2 = _norm(result.get("admin2", ""))
    region = _norm(result.get("region", ""))

    if country_hint:
        if country_hint == country or country_hint == code:
            return True
        if _is_india_hint(country_hint) and country == "india":
            return True
    if region_hint:
        if region_hint in {admin1, admin2, region}:
            return True
    return False


def _normalize_result(result: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "raw": result,
        "name": _clean_name(result.get("name", "")),
        "country": _norm(result.get("country", "")),
        "country_code": _norm(result.get("country_code", "")),
        "admin1": _norm(result.get("admin1", "")),
        "admin2": _norm(result.get("admin2", "")),
        "region": _norm(result.get("region", "")),
        "feature_type": _norm(result.get("feature_type", "")),
        "lat": float(result.get("latitude", 0.0)),
        "lon": float(result.get("longitude", 0.0)),
        "population": result.get("population") or 0,
    }


async def geocode_city(city: str, country: Optional[str] = None) -> Dict[str, Any]:
    """Resolve a city name to coordinates using Open-Meteo Geocoding API.

    Accepts "City", "City, Country" or "City, State, Country" input.
    Normalizes and deduplicates equivalent results before ambiguity detection,
    so duplicate representations of the same location (e.g. Kashmir, India
    returned with slightly different centroid coordinates) are collapsed into
    one result. Genuinely distinct locations still produce a clarification error.
    """
    raw = city.strip()
    hint_country: Optional[str] = country
    hint_region: Optional[str] = None
    city_part = raw

    # Support "City, Country" and "City, State, Country" input, any spacing.
    if "," in raw:
        parts = [part.strip() for part in raw.split(",") if part.strip()]
        city_part = parts[0]
        if len(parts) > 1:
            hint_country = parts[-1]
            if len(parts) > 2:
                hint_region = parts[-2]

    if not city_part:
        raise WeatherServiceError(detail="City name cannot be empty", status_code=400)

    params = {
        "name": city_part,
        "count": 10,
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

    try:
        data = response.json()
    except (ValueError, TypeError) as exc:
        raise WeatherServiceError(
            detail="Geocoding service returned an invalid response",
            status_code=502,
        ) from exc

    raw_results: List[Dict[str, Any]] = data.get("results") or []
    if not raw_results:
        raise WeatherServiceError(detail=f"Location '{city_part}' not found", status_code=400)

    target = _clean_name(city_part)
    country_hint = _norm(hint_country) if hint_country else None
    region_hint = _norm(hint_region) if hint_region else None

    # Keep results whose name matches the queried city.
    candidates: List[Dict[str, Any]] = [
        _normalize_result(result)
        for result in raw_results
        if _clean_name(result.get("name", "")) == target
    ]
    if not candidates:
        candidates = [_normalize_result(result) for result in raw_results]

    # Apply explicit country/region hint filtering. Reject results from
    # unrelated countries when the user named one.
    if country_hint:
        country_filtered = [
            c for c in candidates if _matches_hint(c["raw"], country_hint, None)
        ]
        if not country_filtered:
            top = raw_results[0]
            raise WeatherServiceError(
                detail=(
                    f"Location '{city_part}' not found in {hint_country}. "
                    f"Did you mean {top.get('name')}, {top.get('country')}?"
                ),
                status_code=400,
            )
        candidates = country_filtered
    if region_hint and candidates:
        region_filtered = [
            c for c in candidates if _matches_hint(c["raw"], None, region_hint)
        ]
        if region_filtered:
            candidates = region_filtered

    # De-duplicate equivalent representations of the same geographic entity.
    # Two results merge only when they share name + country AND their
    # coordinates are within tolerance; distinct towns keep separate entries.
    unique: List[Dict[str, Any]] = []
    for candidate in candidates:
        merged = False
        for existing in unique:
            if (
                candidate["name"] == existing["name"]
                and _same_country(candidate["raw"], existing["raw"])
                and _coord_close((candidate["lat"], candidate["lon"]), (existing["lat"], existing["lon"]))
            ):
                merged = True
                if _more_informative(candidate, existing):
                    idx = unique.index(existing)
                    unique[idx] = candidate
                break
        if not merged:
            unique.append(candidate)

    if not unique:
        top = raw_results[0]
        raise WeatherServiceError(
            detail=(
                f"Location '{city_part}' not found in {hint_country}. "
                f"Did you mean {top.get('name')}, {top.get('country')}?"
            ),
            status_code=400,
        )

    if len(unique) == 1:
        chosen = unique[0]
    else:
        options = "; ".join(_location_label(c["raw"]) for c in unique[:5])
        raise WeatherServiceError(
            detail=(
                f"Multiple locations match '{city_part}': {options}. "
                f"Please specify a state or country (e.g. 'Kochi, Kerala, India')."
            ),
            status_code=400,
        )

    chosen_raw = chosen["raw"]
    return {
        "name": chosen_raw.get("name", city_part),
        "latitude": chosen["lat"],
        "longitude": chosen["lon"],
        "country": chosen_raw.get("country", ""),
        "country_code": chosen_raw.get("country_code", ""),
        "region": chosen_raw.get("admin1") or chosen_raw.get("region", ""),
        "feature_type": chosen_raw.get("feature_type", ""),
        "location_type": chosen_raw.get("feature_type", "place"),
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

    try:
        data = response.json()
    except (ValueError, TypeError) as exc:
        raise WeatherServiceError(
            detail="Weather service returned an invalid response",
            status_code=502,
        ) from exc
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
