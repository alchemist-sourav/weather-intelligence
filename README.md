# Weather Intelligence

**Project author:** Sourav S.  
**Assessment context:** Software Engineer Intern – AI/ML Technical Assessment

A full-stack weather application that retrieves real-time weather data using the Open-Meteo API, stores search history in a database, and provides a responsive frontend interface.

## About Product Manager Accelerator

Product Manager Accelerator (PMA) is an education and career-development organization that supports product management professionals at different stages of their careers, from students pursuing entry-level roles to experienced product leaders. Its programs focus on developing product-management and leadership skills through career guidance, training, interview preparation, mentorship, and a professional community. This description is paraphrased from the [Product Manager Accelerator LinkedIn page](https://www.linkedin.com/school/pmaccelerator/).

This project was prepared by **Sourav S.** as part of the Software Engineer Intern – AI/ML technical assessment. The project is an independent assessment submission and does not imply product endorsement by PMA.

## Problem Statement

Build a weather application that allows users to search for weather by city name, view current conditions, save search history, and manage saved records through REST APIs. The application must integrate with external weather APIs, persist data to PostgreSQL, and provide a modern responsive UI.

## Features

- **City Search**: Search for weather by city name using Open-Meteo Geocoding API
- **Real-time Weather**: Current temperature, feels-like, humidity, wind speed, pressure, and weather conditions
- **Weather Descriptions**: Human-readable weather condition descriptions based on WMO weather codes
- **Search History**: View and manage previously searched locations
- **CRUD Operations**: Create, read, update, and delete saved weather records via REST API
- **Pagination**: Paginated weather record listing with optional city filtering
- **Responsive UI**: Modern, mobile-friendly frontend built with Next.js and Tailwind CSS
- **API Documentation**: Interactive Swagger UI at `/docs`
- **Health Check**: `/health` endpoint for monitoring

## Technology Stack

### Backend
- Python 3.13
- FastAPI (web framework)
- SQLAlchemy 2.x (ORM)
- Pydantic v2 (data validation)
- Pydantic Settings (configuration management)
- Psycopg 3 (PostgreSQL driver)
- HTTPX (async HTTP client)
- Uvicorn (ASGI server)
- Pytest (testing)

### Database
- SQLite is the default database for local development and the configuration used for this assessment.
- SQLAlchemy ORM manages persistence.
- The PostgreSQL driver is included, and a PostgreSQL database can be configured through `DATABASE_URL`; a hosted Supabase database is not currently configured.

### External API
- Open-Meteo Geocoding API (city to coordinates)
- Open-Meteo Forecast API (weather data)

### Frontend
- Next.js 14 (App Router)
- React 18
- TypeScript
- Tailwind CSS
- Lucide React (icons)

### Deployment
- The assessment application is configured for local development; it is not currently deployed to Render or Vercel.
- Render and Vercel configuration files are included as deployment starting points.

## Project Directory Structure

```
weather-intelligence/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app entry point
│   │   ├── core/
│   │   │   ├── __init__.py
│   │   │   ├── config.py           # Pydantic settings configuration
│   │   │   └── database.py         # SQLAlchemy engine & session
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   └── v1/
│   │   │       ├── __init__.py
│   │   │       ├── router.py       # API v1 router
│   │   │       └── endpoints/
│   │   │           ├── __init__.py
│   │   │           └── weather.py  # Weather CRUD endpoints
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   └── weather.py          # SQLAlchemy WeatherRecord model
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   └── weather.py          # Pydantic schemas
│   │   └── services/
│   │       ├── __init__.py
│   │       └── weather_service.py  # Open-Meteo API integration
│   ├── tests/
│   │   └── test_weather.py         # Pytest test suite
│   ├── .env.example                # Environment variables template
│   ├── .gitignore                  # Git ignore rules
│   ├── requirements.txt            # Python dependencies
│   └── render.yaml                 # Render deployment config
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   │   ├── layout.tsx          # Root layout
│   │   │   ├── page.tsx            # Main page (weather dashboard)
│   │   │   └── globals.css         # Global styles
│   │   ├── components/             # (components embedded in page.tsx)
│   │   ├── lib/
│   │   │   └── api.ts              # API client
│   │   └── types/
│   │       └── weather.ts          # TypeScript types
│   ├── .env.example                # Frontend environment variables
│   ├── .gitignore                  # Git ignore rules
│   ├── next.config.js              # Next.js config
│   ├── package.json                # Node dependencies
│   ├── postcss.config.js           # PostCSS config
│   ├── tailwind.config.js          # Tailwind config
│   ├── tsconfig.json               # TypeScript config
│   └── vercel.json                 # Vercel deployment config
└── README.md
```

## Prerequisites

- Python 3.13+
- Node.js 18+
- No hosted database or cloud account is required for local development.

## Local Installation

### Backend

1. Navigate to the backend directory:
   ```bash
   cd backend
   ```

2. Create a virtual environment:
   ```bash
   python -m venv .venv
   .venv\Scripts\Activate.ps1  # Windows
   # or
   source .venv/bin/activate  # macOS/Linux
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Create a `.env` file from the example:
   ```bash
   copy .env.example .env  # Windows
   # or
   cp .env.example .env  # macOS/Linux
   ```

5. For local development, the default SQLite database is used automatically. You can leave `DATABASE_URL` unset. To use PostgreSQL instead, set a valid PostgreSQL connection URL in `.env`.

6. Run the backend:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

7. Access the API at `http://127.0.0.1:8001` and Swagger docs at `http://127.0.0.1:8001/docs`

### Frontend

1. Navigate to the frontend directory:
   ```bash
   cd frontend
   ```

2. Install dependencies:
   ```bash
   npm install
   ```

3. Create a `.env.local` file:
   ```
   NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
   ```

4. Run the development server:
   ```bash
   npm run dev
   ```

5. Access the frontend at `http://localhost:3000`

## Environment Configuration

### Backend (.env)

| Variable | Description | Default | Required |
|----------|-------------|---------|----------|
| `DATABASE_URL` | PostgreSQL connection string | `sqlite:///./weather.db` | No (for local dev) |
| `APP_ENV` | Application environment | `development` | No |
| `DEBUG` | Debug mode | `false` | No |
| `API_V1_PREFIX` | API route prefix | `/api/v1` | No |
| `CORS_ORIGINS` | Allowed CORS origins (comma-separated) | `http://localhost:3000` | No |
| `GEOCODE_TIMEOUT` | Geocoding API timeout (seconds) | `10` | No |
| `FORECAST_TIMEOUT` | Weather API timeout (seconds) | `15` | No |

### Frontend (.env.local)

| Variable | Description | Default |
|----------|-------------|---------|
| `NEXT_PUBLIC_API_URL` | Backend API base URL | `http://127.0.0.1:8001` |

## Database Setup

The application uses SQLAlchemy ORM. Tables are created automatically on application startup via `Base.metadata.create_all()`.

### For Supabase PostgreSQL:

1. Create a Supabase project at https://supabase.com
2. Get your database connection string from the Supabase dashboard
3. Set `DATABASE_URL` in your `.env`:
   ```
   DATABASE_URL="postgresql+psycopg://postgres:password@host.supabase.co:5432/postgres"
   ```
4. Start the application - tables will be created automatically

### For Local Development (SQLite):

The default `DATABASE_URL="sqlite:///./weather.db"` creates a local SQLite database file. No additional setup required.

## Running the Backend

```bash
cd backend
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

### Available Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Root API info |
| GET | `/health` | Health check |
| GET | `/docs` | Swagger API documentation |
| POST | `/api/v1/weather/search` | Search weather by city |
| GET | `/api/v1/weather/` | List weather records (paginated) |
| GET | `/api/v1/weather/{id}` | Get single weather record |
| PUT | `/api/v1/weather/{id}` | Update a saved record by fetching weather for a new city |
| DELETE | `/api/v1/weather/{id}` | Delete weather record |

### Example Request

```bash
curl -X POST http://127.0.0.1:8001/api/v1/weather/search \
  -H "Content-Type: application/json" \
  -d '{"city": "London"}'
```

### Example Response

```json
{
  "id": 1,
  "city": "London",
  "country": "United Kingdom",
  "latitude": 51.5074,
  "longitude": -0.1278,
  "temperature": 15.5,
  "feels_like": 14.2,
  "humidity": 65,
  "wind_speed": 10.2,
  "weather_code": 0,
  "weather_description": "Clear sky",
  "pressure": 1013.2,
  "air_quality": null,
  "raw_api_response": {...},
  "created_at": "2024-01-15T10:30:00",
  "updated_at": "2024-01-15T10:30:00"
}
```

## Running the Frontend

```bash
cd frontend
npm run dev
```

The frontend will be available at `http://localhost:3000`.

## Testing

### Backend Tests

```bash
cd backend
python -m pytest tests/ -v
```

The test suite covers root and health endpoints, weather search and validation, history listing and filtering, individual record retrieval, create/update/delete operations, geocoding and weather-service failures, and database operations. Run the command above to see the current test count and results.

### Frontend Type Check

```bash
cd frontend
npx tsc --noEmit
```

### Frontend Production Build

```bash
cd frontend
npm run build
```

## Deployment

### Backend (Render)

1. Push your code to a GitHub repository
2. Connect Render to your GitHub repo
3. Create a new Web Service on Render
4. Configure:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
5. Add environment variables in Render dashboard:
   - `DATABASE_URL`: Your Supabase PostgreSQL connection string
   - `APP_ENV`: `production`
   - `DEBUG`: `false`
   - `CORS_ORIGINS`: Your Vercel frontend URL
6. Deploy

Render configuration file: `backend/render.yaml`

### Frontend (Vercel)

1. Push your code to a GitHub repository
2. Connect Vercel to your GitHub repo
3. Import the frontend project
4. Configure:
   - **Framework**: Next.js
   - **Build Command**: `npm run build`
   - **Output Directory**: `.next`
5. Add environment variable:
   - `NEXT_PUBLIC_API_URL`: Your Render backend URL (e.g., `https://your-app.onrender.com`)
6. Deploy

Vercel configuration file: `frontend/vercel.json`

### Database (Supabase)

1. Create a project at https://supabase.com
2. Go to Settings > Database to get your connection string
3. Use the connection string as `DATABASE_URL` in your backend environment variables
4. Format: `postgresql+psycopg://user:password@host:port/dbname`

## API Endpoints Documentation

Interactive API documentation is available at `/docs` when the backend is running.

### POST /api/v1/weather/search

Search for weather by city name. Resolves coordinates via Open-Meteo Geocoding API, retrieves weather data, and stores the result.

**Request Body:**
```json
{
  "city": "London"
}
```

**Response (201):**
```json
{
  "id": 1,
  "city": "London",
  "country": "United Kingdom",
  "temperature": 15.5,
  ...
}
```

### GET /api/v1/weather/

List saved weather records with pagination and optional city filtering.

**Query Parameters:**
- `page`: Page number (default: 1)
- `per_page`: Items per page (default: 10, max: 100)
- `city`: Filter by city name (optional)

### GET /api/v1/weather/{id}

Retrieve a specific weather record by ID.

### DELETE /api/v1/weather/{id}

Delete a weather record by ID. Returns 204 on success.

## Project Information

- **Author:** Sourav S.
- **Organization information:** See [About Product Manager Accelerator](#about-product-manager-accelerator) above.
- **Weather data provider:** [Open-Meteo](https://open-meteo.com/).

## Future Improvements

- User authentication and authorization
- Weather forecast (multi-day)
- Air quality index integration
- Weather alerts and notifications
- Unit preference (Celsius/Fahrenheit)
- Favorite locations
- Export weather data (CSV/JSON)
- Dark mode theme

## License

MIT License