import os
import sys
import asyncio

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from unittest.mock import patch, AsyncMock, MagicMock

import httpx

from app.main import app
from app.core.database import Base
from app.models.weather import WeatherRecord
from app.core.database import get_db

# Use in-memory SQLite for tests with StaticPool to share connection
from sqlalchemy.pool import StaticPool

TEST_DATABASE_URL = "sqlite:///:memory:"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="function", autouse=True)
def setup_database():
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)


@pytest.fixture(scope="function")
def db_session():
    db = TestingSessionLocal()
    yield db
    db.close()


@pytest.fixture(scope="function")
def client():
    with TestClient(app) as c:
        yield c


class TestRootEndpoint:
    def test_root(self, client):
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Weather Intelligence API"
        assert data["version"] == "1.0.0"

    def test_health(self, client):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json() == {"status": "ok"}


class TestWeatherSearch:
    def test_search_weather_empty_city(self, client):
        response = client.post("/api/v1/weather/search", json={"city": ""})
        assert response.status_code == 422

    def test_search_weather_whitespace_city(self, client):
        response = client.post("/api/v1/weather/search", json={"city": "   "})
        assert response.status_code == 422

    def test_search_weather_missing_city(self, client):
        response = client.post("/api/v1/weather/search", json={})
        assert response.status_code == 422

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_search_weather_success(self, mock_client_class, client, db_session):
        mock_geo_response = MagicMock()
        mock_geo_response.status_code = 200
        mock_geo_response.json.return_value = {
            "results": [
                {
                    "name": "London",
                    "latitude": 51.5074,
                    "longitude": -0.1278,
                    "country": "United Kingdom",
                    "region": "England",
                }
            ]
        }
        mock_geo_response.raise_for_status = MagicMock()

        mock_weather_response = MagicMock()
        mock_weather_response.status_code = 200
        mock_weather_response.json.return_value = {
            "latitude": 51.5074,
            "longitude": -0.1278,
            "current_weather": {
                "temperature": 15.5,
                "windspeed": 10.2,
                "weather_code": 0,
                "pressure": 1013.2,
            },
            "hourly": {"relativehumidity_2m": [65]},
        }
        mock_weather_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=[mock_geo_response, mock_weather_response])
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        response = client.post("/api/v1/weather/search", json={"city": "London"})
        assert response.status_code == 201
        data = response.json()
        assert data["city"] == "London"
        assert data["temperature"] == 15.5
        assert data["humidity"] == 65
        assert data["weather_code"] == 0
        assert data["weather_description"] == "Clear sky"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_search_weather_city_not_found(self, mock_client_class, client):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": []}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        response = client.post("/api/v1/weather/search", json={"city": "NonExistentCity12345"})
        assert response.status_code == 400


class TestWeatherList:
    def test_list_weather_empty(self, client):
        response = client.get("/api/v1/weather/")
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0

    def test_list_weather_with_pagination(self, client, db_session):
        for i in range(15):
            record = WeatherRecord(
                city=f"City{i}",
                country="Test",
                latitude=51.5,
                longitude=-0.1,
                temperature=20.0,
                feels_like=19.0,
                humidity=60,
                wind_speed=5.0,
                weather_code=0,
                weather_description="Clear sky",
                pressure=1013.0,
                raw_api_response={},
            )
            db_session.add(record)
        db_session.commit()

        response = client.get("/api/v1/weather/?page=1&per_page=10")
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 10
        assert data["total"] == 15
        assert data["total_pages"] == 2

    def test_list_weather_filter_by_city(self, client, db_session):
        record1 = WeatherRecord(
            city="London", country="UK", latitude=51.5, longitude=-0.1,
            temperature=15.0, feels_like=14.0, humidity=70, wind_speed=5.0,
            weather_code=0, weather_description="Clear sky", raw_api_response={},
        )
        record2 = WeatherRecord(
            city="Paris", country="FR", latitude=48.8, longitude=2.3,
            temperature=18.0, feels_like=17.0, humidity=65, wind_speed=7.0,
            weather_code=2, weather_description="Partly cloudy", raw_api_response={},
        )
        db_session.add_all([record1, record2])
        db_session.commit()

        response = client.get("/api/v1/weather/?city=London")
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert data["items"][0]["city"] == "London"


class TestWeatherSingleRecord:
    def test_get_weather_record_not_found(self, client):
        response = client.get("/api/v1/weather/999")
        assert response.status_code == 404

    def test_delete_weather_record_not_found(self, client):
        response = client.delete("/api/v1/weather/999")
        assert response.status_code == 404

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_get_weather_record_success(self, mock_client_class, client, db_session):
        mock_geo_response = MagicMock()
        mock_geo_response.status_code = 200
        mock_geo_response.json.return_value = {
            "results": [
                {
                    "name": "Tokyo",
                    "latitude": 35.6762,
                    "longitude": 139.6503,
                    "country": "Japan",
                    "region": "",
                }
            ]
        }
        mock_geo_response.raise_for_status = MagicMock()

        mock_weather_response = MagicMock()
        mock_weather_response.status_code = 200
        mock_weather_response.json.return_value = {
            "latitude": 35.6762,
            "longitude": 139.6503,
            "current_weather": {
                "temperature": 22.0,
                "windspeed": 8.5,
                "weather_code": 1,
                "pressure": 1015.0,
            },
            "hourly": {"relativehumidity_2m": [55]},
        }
        mock_weather_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=[mock_geo_response, mock_weather_response])
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        search_response = client.post("/api/v1/weather/search", json={"city": "Tokyo"})
        assert search_response.status_code == 201
        record_id = search_response.json()["id"]

        response = client.get(f"/api/v1/weather/{record_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == record_id
        assert data["city"] == "Tokyo"

    def test_delete_weather_record_success(self, client, db_session):
        record = WeatherRecord(
            city="Berlin", country="DE", latitude=52.5, longitude=13.4,
            temperature=18.0, feels_like=17.0, humidity=65, wind_speed=6.0,
            weather_code=3, weather_description="Overcast", raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()
        record_id = record.id

        response = client.delete(f"/api/v1/weather/{record_id}")
        assert response.status_code == 204

        response = client.get(f"/api/v1/weather/{record_id}")
        assert response.status_code == 404


class TestWeatherUpdate:
    def create_record(self, db_session):
        record = WeatherRecord(
            city="Kollam",
            country="India",
            latitude=8.89,
            longitude=76.63,
            temperature=30.0,
            feels_like=31.0,
            humidity=80,
            wind_speed=5.0,
            weather_code=2,
            weather_description="Partly cloudy",
            pressure=1012.0,
            raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()
        db_session.refresh(record)
        return record

    def test_update_weather_record_success(self, client, db_session):
        record = self.create_record(db_session)
        record_id = record.id
        geocoded = {
            "name": "Alappuzha",
            "latitude": 9.4981,
            "longitude": 76.3388,
            "country": "India",
        }
        weather_data = {
            "city": "Alappuzha",
            "latitude": 9.4981,
            "longitude": 76.3388,
            "temperature": 29.0,
            "feels_like": 30.0,
            "humidity": 75,
            "wind_speed": 4.5,
            "weather_code": 1,
            "weather_description": "Mainly clear",
            "pressure": 1013.0,
            "raw_api_response": {},
        }
        with patch(
            "app.api.v1.endpoints.weather.service.geocode_city",
            new_callable=AsyncMock,
            return_value=geocoded,
        ), patch(
            "app.api.v1.endpoints.weather.service.get_weather_by_coordinates",
            new_callable=AsyncMock,
            return_value=weather_data,
        ):
            response = client.put(
                f"/api/v1/weather/{record_id}",
                json={"city": "Alappuzha"},
            )
        assert response.status_code == 200
        assert response.json()["city"] == "Alappuzha"
        assert response.json()["temperature"] == 29.0
        assert response.json()["id"] == record_id
        updated_record = (
            db_session.query(WeatherRecord)
            .filter(WeatherRecord.id == record_id)
            .first()
        )
        db_session.expire_all()
        updated_record = (
            db_session.query(WeatherRecord)
            .filter(WeatherRecord.id == record_id)
            .first()
        )
        assert updated_record.city == "Alappuzha"
        assert updated_record.temperature == 29.0

    def test_update_weather_record_not_found(self, client):
        response = client.put(
            "/api/v1/weather/999",
            json={"city": "Alappuzha"},
        )
        assert response.status_code == 404

    def test_update_weather_record_empty_city(self, client, db_session):
        record = self.create_record(db_session)
        response = client.put(
            f"/api/v1/weather/{record.id}",
            json={"city": "   "},
        )
        assert response.status_code == 422

    def test_update_weather_record_service_failure(self, client, db_session):
        from app.services.weather_service import WeatherServiceError

        record = self.create_record(db_session)
        with patch(
            "app.api.v1.endpoints.weather.service.geocode_city",
            new_callable=AsyncMock,
            side_effect=WeatherServiceError(
                "Geocoding service unavailable",
                status_code=502,
            ),
        ):
            response = client.put(
                f"/api/v1/weather/{record.id}",
                json={"city": "Alappuzha"},
            )
        assert response.status_code == 502


class TestWeatherService:
    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_success(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "name": "London",
                    "latitude": 51.5074,
                    "longitude": -0.1278,
                    "country": "United Kingdom",
                    "region": "England",
                }
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        result = asyncio.run(service.geocode_city("London"))
        assert result["name"] == "London"
        assert result["latitude"] == 51.5074
        assert result["country"] == "United Kingdom"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_not_found(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": []}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("NonExistentCity"))
        assert "not found" in str(exc_info.value.detail).lower()
        assert exc_info.value.status_code == 400

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_kochi_india_preferred(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                },
                {
                    "name": "Kochi",
                    "latitude": 9.93,
                    "longitude": 76.26,
                    "country": "India",
                    "region": "Kerala",
                },
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        result = asyncio.run(service.geocode_city("Kochi, India"))
        assert result["country"] == "India"
        assert result["region"] == "Kerala"
        assert result["latitude"] == 9.93

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_india_state_hint(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                },
                {
                    "name": "Kochi",
                    "latitude": 9.93,
                    "longitude": 76.26,
                    "country": "India",
                    "region": "Kerala",
                },
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        result = asyncio.run(service.geocode_city("Kochi, Kerala"))
        assert result["country"] == "India"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_ambiguous_raises(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                },
                {
                    "name": "Kochi",
                    "latitude": 9.93,
                    "longitude": 76.26,
                    "country": "India",
                    "region": "Kerala",
                },
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("Kochi"))
        assert exc_info.value.status_code == 400
        assert "Multiple locations" in exc_info.value.detail
        assert "India" in exc_info.value.detail
        assert "Japan" in exc_info.value.detail

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_not_found_in_hinted_country(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                }
            ]
        }
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("Kochi, India"))
        assert exc_info.value.status_code == 400
        assert "not found in India" in exc_info.value.detail

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocode_city_non_json_response(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("London"))
        assert exc_info.value.status_code == 502

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_get_weather_by_coordinates_non_json_response(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.get_weather_by_coordinates(51.5, -0.1, "London"))
        assert exc_info.value.status_code == 502

    def test_normalize_weather_data(self):
        from app.services.weather_service import normalize_weather_data

        api_data = {
            "latitude": 51.5074,
            "longitude": -0.1278,
            "current_weather": {
                "temperature": 15.5,
                "windspeed": 10.2,
                "weathercode": 0,
            },
            "hourly": {
                "relativehumidity_2m": [65],
                "pressure_msl": [1013.2],
            },
        }

        result = normalize_weather_data(api_data, "London")
        assert result["city"] == "London"
        assert result["temperature"] == 15.5
        assert result["humidity"] == 65
        assert result["wind_speed"] == 10.2
        assert result["weather_code"] == 0
        assert result["weather_description"] == "Clear sky"
        assert result["pressure"] == 1013.2


class TestDatabase:
    def test_record_creation(self, db_session):
        record = WeatherRecord(
            city="TestCity", country="TestCountry", latitude=1.0, longitude=2.0,
            temperature=20.0, feels_like=19.0, humidity=50, wind_speed=5.0,
            weather_code=0, weather_description="Clear sky",
            raw_api_response={"key": "value"},
        )
        db_session.add(record)
        db_session.commit()
        db_session.refresh(record)

        assert record.id is not None
        assert record.city == "TestCity"
        assert record.created_at is not None

    def test_record_retrieval(self, db_session):
        record = WeatherRecord(
            city="RetrievalCity", country="Test", latitude=1.0, longitude=2.0,
            temperature=20.0, feels_like=19.0, humidity=50, wind_speed=5.0,
            weather_code=0, weather_description="Clear sky", raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()

        retrieved = db_session.query(WeatherRecord).filter_by(city="RetrievalCity").first()
        assert retrieved is not None
        assert retrieved.city == "RetrievalCity"

    def test_record_update(self, db_session):
        record = WeatherRecord(
            city="UpdateCity", country="Test", latitude=1.0, longitude=2.0,
            temperature=20.0, feels_like=19.0, humidity=50, wind_speed=5.0,
            weather_code=0, weather_description="Clear sky", raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()

        record.temperature = 25.0
        db_session.commit()

        updated = db_session.query(WeatherRecord).filter_by(city="UpdateCity").first()
        assert updated.temperature == 25.0

    def test_record_deletion(self, db_session):
        record = WeatherRecord(
            city="DeleteCity", country="Test", latitude=1.0, longitude=2.0,
            temperature=20.0, feels_like=19.0, humidity=50, wind_speed=5.0,
            weather_code=0, weather_description="Clear sky", raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()
        record_id = record.id

        db_session.delete(record)
        db_session.commit()

        deleted = db_session.query(WeatherRecord).filter_by(id=record_id).first()
        assert deleted is None


class TestWeatherSearchResolved:
    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_search_weather_stores_resolved_city_and_country(self, mock_client_class, client, db_session):
        mock_geo_response = MagicMock()
        mock_geo_response.status_code = 200
        mock_geo_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                },
                {
                    "name": "Kochi",
                    "latitude": 9.93,
                    "longitude": 76.26,
                    "country": "India",
                    "region": "Kerala",
                },
            ]
        }
        mock_geo_response.raise_for_status = MagicMock()

        mock_weather_response = MagicMock()
        mock_weather_response.status_code = 200
        mock_weather_response.json.return_value = {
            "latitude": 9.93,
            "longitude": 76.26,
            "current_weather": {
                "temperature": 28.0,
                "windspeed": 12.0,
                "weather_code": 1,
                "pressure": 1010.0,
            },
            "hourly": {"relativehumidity_2m": [70]},
        }
        mock_weather_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=[mock_geo_response, mock_weather_response])
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        response = client.post("/api/v1/weather/search", json={"city": "Kochi, India"})
        assert response.status_code == 201
        data = response.json()
        assert data["city"] == "Kochi"
        assert data["country"] == "India"
        assert data["temperature"] == 28.0

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_search_weather_ambiguous_location_returns_400(self, mock_client_class, client):
        mock_geo_response = MagicMock()
        mock_geo_response.status_code = 200
        mock_geo_response.json.return_value = {
            "results": [
                {
                    "name": "Kochi",
                    "latitude": 35.42,
                    "longitude": 139.42,
                    "country": "Japan",
                    "region": "",
                },
                {
                    "name": "Kochi",
                    "latitude": 9.93,
                    "longitude": 76.26,
                    "country": "India",
                    "region": "Kerala",
                },
            ]
        }
        mock_geo_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_geo_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        response = client.post("/api/v1/weather/search", json={"city": "Kochi"})
        assert response.status_code == 400
        assert "Multiple locations" in response.json()["detail"]


class TestWeatherDeleteHttp204:
    def test_delete_returns_204_and_no_body(self, client, db_session):
        record = WeatherRecord(
            city="Oslo", country="NO", latitude=59.9, longitude=10.7,
            temperature=5.0, feels_like=4.0, humidity=80, wind_speed=3.0,
            weather_code=0, weather_description="Clear sky", raw_api_response={},
        )
        db_session.add(record)
        db_session.commit()
        record_id = record.id

        response = client.delete(f"/api/v1/weather/{record_id}")
        assert response.status_code == 204
        assert response.content == b""

        response = client.get(f"/api/v1/weather/{record_id}")
        assert response.status_code == 404


class TestGeocodingDedupAndMatching:
    """Tests for geocoding normalization, deduplication and matching."""

    def _mock_geo(self, mock_client_class, results):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"results": results}
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)
        return service

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_kashmir_india_duplicate_results_deduped(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kashmir",
                "latitude": 34.0837,
                "longitude": 74.7973,
                "country": "India",
                "country_code": "IN",
                "admin1": "Jammu and Kashmir",
                "feature_type": "region",
                "region": "Jammu and Kashmir",
                "population": 1000,
            },
            {
                "name": "Kashmir",
                "latitude": 34.1,
                "longitude": 74.8,
                "country": "India",
                "country_code": "IN",
                "admin1": "Jammu and Kashmir",
                "feature_type": "region",
                "region": "Jammu and Kashmir",
                "population": 1000,
            },
        ])
        result = asyncio.run(service.geocode_city("Kashmir,India"))
        assert result["country"] == "India"
        assert result["country_code"] == "IN"
        assert result["feature_type"] == "region"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_kashmir_india_spaced_duplicate_results_deduped(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kashmir",
                "latitude": 34.0837,
                "longitude": 74.7973,
                "country": "India",
                "country_code": "IN",
                "admin1": "Jammu and Kashmir",
                "feature_type": "region",
            },
            {
                "name": "Kashmir",
                "latitude": 34.1,
                "longitude": 74.8,
                "country": "India",
                "country_code": "IN",
                "admin1": "Jammu and Kashmir",
                "feature_type": "region",
            },
        ])
        result = asyncio.run(service.geocode_city("  KASHMIR  ,  INDIA  "))
        assert result["country"] == "India"
        assert result["name"] == "Kashmir"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_same_name_distinct_locations_same_country_ambiguous(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kochi",
                "latitude": 9.93,
                "longitude": 76.26,
                "country": "India",
                "country_code": "IN",
                "admin1": "Kerala",
                "feature_type": "city",
            },
            {
                "name": "Kochi",
                "latitude": 28.6,
                "longitude": 77.2,
                "country": "India",
                "country_code": "IN",
                "admin1": "Delhi",
                "feature_type": "city",
            },
        ])
        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("Kochi, India"))
        assert exc_info.value.status_code == 400
        assert "Multiple locations" in exc_info.value.detail
        assert "Kerala" in exc_info.value.detail
        assert "Delhi" in exc_info.value.detail

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_kochi_india_versus_kochi_japan(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kochi",
                "latitude": 35.42,
                "longitude": 139.42,
                "country": "Japan",
                "country_code": "JP",
                "feature_type": "city",
            },
            {
                "name": "Kochi",
                "latitude": 9.93,
                "longitude": 76.26,
                "country": "India",
                "country_code": "IN",
                "admin1": "Kerala",
                "feature_type": "city",
            },
        ])
        result = asyncio.run(service.geocode_city("Kochi, India"))
        assert result["country"] == "India"
        assert result["country_code"] == "IN"
        assert abs(result["latitude"] - 9.93) < 0.001

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_kochi_kerala_india_region_hint(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kochi",
                "latitude": 35.42,
                "longitude": 139.42,
                "country": "Japan",
                "country_code": "JP",
                "feature_type": "city",
            },
            {
                "name": "Kochi",
                "latitude": 9.93,
                "longitude": 76.26,
                "country": "India",
                "country_code": "IN",
                "admin1": "Kerala",
                "feature_type": "city",
                "region": "Kerala",
            },
        ])
        result = asyncio.run(service.geocode_city("Kochi, Kerala, India"))
        assert result["country"] == "India"
        assert result["region"] == "Kerala"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_country_code_matching(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "London",
                "latitude": 51.5074,
                "longitude": -0.1278,
                "country": "United Kingdom",
                "country_code": "GB",
                "feature_type": "city",
            },
            {
                "name": "London",
                "latitude": 42.9,
                "longitude": -81.2,
                "country": "Canada",
                "country_code": "CA",
                "feature_type": "city",
            },
        ])
        result = asyncio.run(service.geocode_city("London, GB"))
        assert result["country"] == "United Kingdom"
        assert result["country_code"] == "GB"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_country_name_matching(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "London",
                "latitude": 51.5074,
                "longitude": -0.1278,
                "country": "United Kingdom",
                "country_code": "GB",
                "feature_type": "city",
            },
        ])
        result = asyncio.run(service.geocode_city("London, United Kingdom"))
        assert result["country"] == "United Kingdom"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_case_and_whitespace_normalization(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kochi",
                "latitude": 9.93,
                "longitude": 76.26,
                "country": "India",
                "country_code": "IN",
                "feature_type": "city",
            },
        ])
        result = asyncio.run(service.geocode_city("\tKochi,\nIndia\t"))
        assert result["country"] == "India"

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_genuine_ambiguity_after_dedup(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kochi",
                "latitude": 35.42,
                "longitude": 139.42,
                "country": "Japan",
                "country_code": "JP",
                "feature_type": "city",
            },
            {
                "name": "Kochi",
                "latitude": 9.93,
                "longitude": 76.26,
                "country": "India",
                "country_code": "IN",
                "feature_type": "city",
            },
        ])
        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("Kochi"))
        assert exc_info.value.status_code == 400
        assert "Multiple locations" in exc_info.value.detail

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_no_geocoding_results(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [])
        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("NonExistentCity12345"))
        assert exc_info.value.status_code == 400
        assert "not found" in exc_info.value.detail.lower()

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_region_level_result_preserved(self, mock_client_class):
        service = self._mock_geo(mock_client_class, [
            {
                "name": "Kashmir",
                "latitude": 34.0837,
                "longitude": 74.7973,
                "country": "India",
                "country_code": "IN",
                "admin1": "Jammu and Kashmir",
                "feature_type": "region",
                "region": "Jammu and Kashmir",
                "population": 1000,
            },
        ])
        result = asyncio.run(service.geocode_city("Kashmir, India"))
        assert result["country"] == "India"
        assert result["feature_type"] == "region"
        assert result["location_type"] == "region"
        assert abs(result["latitude"] - 34.0837) < 0.001

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_non_json_geocoding_response(self, mock_client_class):
        from app.services import weather_service as service

        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.side_effect = ValueError("Not JSON")
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(return_value=mock_response)
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("London"))
        assert exc_info.value.status_code == 502

    @patch("app.services.weather_service.httpx.AsyncClient")
    def test_geocoding_api_failure(self, mock_client_class):
        from app.services import weather_service as service

        mock_client = AsyncMock()
        mock_client.get = AsyncMock(side_effect=httpx.RequestError("boom"))
        mock_client_class.return_value.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client_class.return_value.__aexit__ = AsyncMock(return_value=False)

        with pytest.raises(service.WeatherServiceError) as exc_info:
            asyncio.run(service.geocode_city("London"))
        assert exc_info.value.status_code == 502
