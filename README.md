# ISP

Full-stack Django application that aggregates data from **NASA APOD** and **WeatherAPI**, caches it with a two-layer strategy (Redis + PostgreSQL), and exposes a REST API with JWT authentication.

## Stack

| Layer | Technology |
|-------|-----------|
| Backend | Django 6, Django REST Framework |
| Auth | JWT in httpOnly cookies (djangorestframework-simplejwt) |
| Database | PostgreSQL 16 |
| Cache / Broker | Redis 7 (DB 0 — Celery, DB 1 — Django cache) |
| Background tasks | Celery + Celery Beat |
| API docs | drf-spectacular (Swagger UI / ReDoc) |
| Static files | Whitenoise + CompressedManifestStaticFilesStorage |
| Container | Docker + Docker Compose |

## Quick start

```bash
cp .env.example .env   # fill in DJANGO_SECRET_KEY and WEATHER_API_KEY
docker compose up --build
```

Services that start:

| Service | Description |
|---------|-------------|
| `web` | Django + gunicorn on port **8001** |
| `db` | PostgreSQL |
| `redis` | Redis |
| `celery-worker` | Async task runner |
| `celery-beat` | Scheduled task scheduler |

App: http://localhost:8001  
Swagger UI: http://localhost:8001/api/docs/  
ReDoc: http://localhost:8001/api/redoc/  
Health check: http://localhost:8001/health/

## Environment variables

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DJANGO_SECRET_KEY` | **prod** | insecure default | Django secret key |
| `WEATHER_API_KEY` | **prod** | — | [weatherapi.com](https://www.weatherapi.com) key |
| `NASA_API_KEY` | No | `DEMO_KEY` | [api.nasa.gov](https://api.nasa.gov) key |
| `DJANGO_DEBUG` | No | `False` | `True` for development |
| `DJANGO_ALLOWED_HOSTS` | No | `localhost,...` | Comma-separated allowed hosts |
| `DJANGO_COOKIE_SECURE` | No | `False` | `True` to set Secure flag on cookies (HTTPS) |
| `POSTGRES_DB` | No | `isp` | Database name |
| `POSTGRES_USER` | No | `isp` | Database user |
| `POSTGRES_PASSWORD` | No | `isp` | Database password |

## API

### Authentication

All data endpoints require a logged-in session (JWT cookie) or `Authorization: Bearer <token>` header.

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/accounts/register/` | Create account |
| `POST` | `/api/accounts/login/` | Login → sets `access_token` + `refresh_token` httpOnly cookies |
| `POST` | `/api/accounts/logout/` | Logout → blacklists refresh token, clears cookies |
| `POST` | `/api/accounts/token/refresh/` | Silent token refresh from cookie |
| `POST` | `/api/token/` | Standard Bearer token (for Swagger UI) |

![img_2.png](img_2.png)

### NASA APOD

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/nasa/apod/` | Today's picture |
| `GET` | `/api/nasa/apod/?date=YYYY-MM-DD` | Picture for a specific date |

Response includes `media_type` (`image` / `video`), SD `image_url`, and HD `hd_image_url`.

![img.png](img.png)

### Weather

| Method | Endpoint | Query params | Description |
|--------|----------|-------------|-------------|
| `GET` | `/api/weather/current/` | `city` | Current weather |
| `GET` | `/api/weather/forecast/` | `city`, `days` (1–7), `weather_type`, `min_temp`, `max_temp`, `ordering` | Forecast with filters |
| `GET` | `/api/weather/cities/` | `q` (min 2 chars) | City autocomplete (proxied from WeatherAPI) |

![img_1.png](img_1.png)

### Infrastructure

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/health/` | DB + Redis latency + circuit breaker states |

## Background tasks (Celery Beat)

| Task | Schedule | Description |
|------|----------|-------------|
| `refresh_current_weather_cache` | Every **30 min** | Re-fetches current weather for top-100 recently accessed cities (5 parallel workers) |
| `refresh_forecast_weather_cache` | Every **3 hours** | Re-fetches forecasts for top-100 recently accessed city/days pairs |
| `prefetch_daily_apod` | **05:05 UTC** daily | Pre-warms NASA APOD cache after NASA publishes at midnight ET |

## Caching strategy

```
Request
  │
  ├── Redis hit  (~1 ms)   → return immediately
  ├── DB hit     (~5 ms)   → warm Redis, return
  └── External API (~500 ms–2 s) → save to DB, warm Redis, return
```

Weather data is cached in PostgreSQL (`WeatherCache`) so Celery tasks know which cities to refresh. NASA APOD is cached in Redis with a 12-hour TTL.

## Circuit Breaker

Both WeatherAPI and NASA API clients use a Redis-backed circuit breaker:

- Opens after **5 consecutive** network / 5xx failures
- Returns `503` immediately (no upstream call) while open
- Auto-resets after **60 seconds** (HALF-OPEN → one probe request)
- **4xx errors do not trip the breaker** — they are caller errors, not upstream failures

Circuit states are visible at `/health/`.

## Request Correlation ID

Every request receives a `X-Request-ID` UUID (generated or forwarded from upstream). It is:

- Echoed back in the response header
- Injected into every log line via `RequestIDLogFilter`

```
2026-04-29 20:37:06 WARNING [b94cf77c-9d6f-4fa4-...] weather.clients: Circuit breaker [weather_api] OPENED
```

## Running tests

```bash
docker compose exec web python manage.py test
```

25 tests covering: registration, login, logout, token refresh, NASA APOD caching, weather caching, input validation, authentication guards.

## Project structure

```
isp/
├── isp/
│   ├── settings.py          # configuration
│   ├── urls.py              # root URL routing
│   ├── circuit_breaker.py   # Redis-backed circuit breaker
│   ├── middleware.py        # Request Correlation ID middleware
│   ├── health.py            # /health/ endpoint
│   └── celery.py            # Celery app
├── accounts/                # registration, login, JWT cookie auth
├── nasa/                    # NASA APOD client, service, cache, tasks
├── weather/                 # WeatherAPI client, service, cache, tasks, filters
├── templates/               # login.html, dashboard.html
├── static/css/              # glassmorphism dark-theme UI
├── Dockerfile
├── docker-compose.yml
├── docker-entrypoint.sh
```
