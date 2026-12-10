from typing import List

import httpx
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.schemas import weather as schemas
from app.models import weather as models
from app.services import weather_service as service

router = APIRouter()


@router.post(
    "/search",
    response_model=schemas.WeatherResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Search for weather by city name",
    description="Accept a city name, resolve it via Open-Meteo Geocoding API, "
    "retrieve current weather via Open-Meteo Forecast API, and store the result.",
)
async def search_weather(
    weather_request: schemas.LocationSearchRequest,
    db: Session = Depends(get_db),
):
    city = weather_request.city

    try:
        geocoded = await service.geocode_city(city)
    except service.WeatherServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    try:
        weather_data = await service.get_weather_by_coordinates(
            latitude=geocoded["latitude"],
            longitude=geocoded["longitude"],
            city=city,
        )
    except service.WeatherServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)
    except httpx.HTTPStatusError:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail="Weather service unavailable")

    db_record = models.WeatherRecord(
        city=weather_data["city"],
        country=geocoded.get("country", ""),
        latitude=weather_data["latitude"],
        longitude=weather_data["longitude"],
        temperature=weather_data["temperature"],
        feels_like=weather_data["feels_like"],
        humidity=weather_data["humidity"],
        wind_speed=weather_data["wind_speed"],
        weather_code=weather_data["weather_code"],
        weather_description=weather_data["weather_description"],
        pressure=weather_data.get("pressure"),
        air_quality=None,
        raw_api_response=weather_data.get("raw_api_response"),
    )

    try:
        db.add(db_record)
        db.commit()
        db.refresh(db_record)
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database error: " + str(exc))

    return db_record


@router.get(
    "/",
    response_model=schemas.WeatherListResponse,
    summary="List saved weather records",
    description="Retrieve paginated saved weather records with optional city filtering.",
)
def list_weather_records(
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=10, ge=1, le=100),
    city: str = Query(default=None, description="Filter by city name"),
    db: Session = Depends(get_db),
):
    query = db.query(models.WeatherRecord)

    if city:
        query = query.filter(models.WeatherRecord.city.ilike(f"%{city}%"))

    total = query.count()
    items = query.offset((page - 1) * per_page).limit(per_page).all()
    total_pages = (total + per_page - 1) // per_page if per_page > 0 else 0

    return {
        "items": items,
        "total": total,
        "page": page,
        "per_page": per_page,
        "total_pages": total_pages,
    }


@router.get(
    "/{weather_id}",
    response_model=schemas.WeatherResponse,
    summary="Get a specific weather record",
    description="Retrieve a saved weather record by its ID.",
)
def get_weather_record(
    weather_id: int,
    db: Session = Depends(get_db),
):
    record = db.query(models.WeatherRecord).filter(models.WeatherRecord.id == weather_id).first()

    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Weather record not found")

    return record


@router.put(
    "/{weather_id}",
    response_model=schemas.WeatherResponse,
    summary="Update a weather record",
    description="Update a saved weather record by re-fetching weather data for its city.",
)
async def put_weather_record(
    weather_id: int,
    weather_request: schemas.LocationSearchRequest,
    db: Session = Depends(get_db),
):
    record = db.query(models.WeatherRecord).filter(models.WeatherRecord.id == weather_id).first()

    if not record:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Weather record not found",
        )
    city = weather_request.city
    # Resolve the updated city
    try:
        geocoded = await service.geocode_city(city)
        weather_data = await service.get_weather_by_coordinates(
            latitude=geocoded["latitude"],
            longitude=geocoded["longitude"],
            city=city,
        )
    except service.WeatherServiceError as exc:
        raise HTTPException(
            status_code=exc.status_code,
            detail=exc.detail,
        )
    except httpx.HTTPStatusError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Weather service unavailable",
        )
    # Update the existing database record
    record.city = weather_data["city"]
    record.country = geocoded.get("country", "")
    record.latitude = weather_data["latitude"]
    record.longitude = weather_data["longitude"]
    record.temperature = weather_data["temperature"]
    record.feels_like = weather_data["feels_like"]
    record.humidity = weather_data["humidity"]
    record.wind_speed = weather_data["wind_speed"]
    record.weather_code = weather_data["weather_code"]
    record.weather_description = weather_data["weather_description"]
    record.pressure = weather_data.get("pressure")
    record.air_quality = None
    record.raw_api_response = weather_data.get("raw_api_response")
    try:
        db.commit()
        db.refresh(record)
    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database error while updating weather record",
        )
    return record


@router.delete(
    "/{weather_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a weather record",
    description="Delete a saved weather record by its ID.",
)
def delete_weather_record(
    weather_id: int,
    db: Session = Depends(get_db),
):
    record = db.query(models.WeatherRecord).filter(models.WeatherRecord.id == weather_id).first()

    if not record:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Weather record not found")

    try:
        db.delete(record)
        db.commit()
    except Exception as exc:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Database error: " + str(exc))

    return None