# API Description

This project integrates two external APIs (WeatherAPI and NASA APOD) and exposes its own REST API for authentication, NASA data, and weather data. All state is cached in a two-layer store (Redis + PostgreSQL) and refreshed by background Celery tasks.

---

## 1. External APIs

### 1.1 WeatherAPI

Service: <https://www.weatherapi.com/>  
Implementation: `weather/clients.py`

API key: `WEATHER_API_KEY` environment variable.

Used endpoints:

| Endpoint | Purpose |
|----------|---------|
| `/current.json` | Current weather by city name |
| `/forecast.json` | Multi-day forecast by city name |
| `/search.json` | City autocomplete search |

The client wraps all three endpoints in a shared `_get()` method that:

- Fast-fails immediately if the **circuit breaker** is open (no network call).
- Records network/5xx errors in the circuit breaker failure counter.
- Raises `WeatherCityNotFoundError` on 4xx responses — these do **not** trip the circuit breaker.
- Calls `record_success()` after each successful response to reset the failure counter.

Fields received from WeatherAPI (current):

- `city`, `country`, `localtime`
- `temperature_c`, `feels_like_c`
- `condition`, `icon`
- `humidity`, `wind_kph`

Fields received from WeatherAPI (forecast, per day):

- `date`, `max_temp_c`, `min_temp_c`, `avg_temp_c`
- `condition`, `icon`, `chance_of_rain`

Received data is stored in the `WeatherCache` table (PostgreSQL) keyed by `(city, cache_type, days)`.

### 1.2 NASA APOD API

Service: <https://api.nasa.gov/>  
Implementation: `nasa/clients.py`

API key: `NASA_API_KEY` environment variable (defaults to `DEMO_KEY`).

Used endpoint: `GET /planetary/apod`

The client uses the same circuit breaker pattern as the weather client: network/5xx errors trip the breaker; the breaker auto-resets after 60 seconds.

Fields received from NASA:

- `date`, `title`, `explanation`
- `media_type` (`image` or `video`)
- `url` (SD image or video page)
- `hdurl` (HD image, may be absent for videos)

Received data is stored in the `NasaPictureOfTheDay` table (PostgreSQL), unique by `date`.

---

## 2. Project REST API

Base path: `/api/`

API documentation:

| URL | Description |
|-----|-------------|
| `/api/docs/` | Swagger UI |
| `/api/redoc/` | ReDoc |
| `/api/schema/` | OpenAPI JSON schema |

---

### 2.1 Register

```
POST /api/accounts/register/
```

Creates a new user account. No authentication required.

Request body:

```json
{
  "username": "alice",
  "password": "securepass1"
}
```

Validation rules:

- `password` — minimum 8 characters, not too common, not entirely numeric (Django built-in validators).

Response `201`:

```json
{
  "username": "alice"
}
```

Passwords are stored hashed via Django's `create_user`.

---

### 2.2 Login

```
POST /api/accounts/login/
```

Authenticates the user and sets two **httpOnly** cookies.

Request body:

```json
{
  "username": "alice",
  "password": "securepass1"
}
```

Response `200`: sets cookies and returns:

```json
{ "detail": "Login successful." }
```

Cookies set:

| Cookie | httpOnly | SameSite | Lifetime |
|--------|----------|----------|----------|
| `access_token` | ✅ | Strict | 15 minutes |
| `refresh_token` | ✅ | Strict | 7 days |

All subsequent requests from the browser send these cookies automatically. No JavaScript can read them (XSS-safe).

---

### 2.3 Logout

```
POST /api/accounts/logout/
```

Requires authentication.

- Blacklists the refresh token in the database (cannot be reused even if stolen).
- Clears both cookies from the browser.

Response `200`:

```json
{ "detail": "Logout successful." }
```

---

### 2.4 Token Refresh

```
POST /api/accounts/token/refresh/
```

Issues a new access token from the `refresh_token` cookie (silent refresh — no credentials needed).

- Refresh token is rotated: old token is blacklisted, new tokens are set in cookies.
- If the refresh token is expired or invalid, cookies are cleared and `401` is returned.

Response `200`:

```json
{ "detail": "Token refreshed." }
```

---

### 2.5 Standard Bearer Token (for Swagger / API clients)

```
POST /api/token/          → { "access": "...", "refresh": "..." }
POST /api/token/refresh/  → { "access": "..." }
```

Used to authenticate directly via `Authorization: Bearer <token>` header when cookies are not available (e.g. Swagger UI, curl).

---

### 2.6 NASA APOD

```
GET /api/nasa/apod/
GET /api/nasa/apod/?date=YYYY-MM-DD
```

Requires authentication. Future dates return `400`.

Cache-Control: `private, max-age=3600`.

Request flow:

1. Check Redis cache → return immediately (~1 ms).
2. Check PostgreSQL → warm Redis, return (~5 ms).
3. Fetch from NASA API → save to DB, warm Redis, return (~500 ms–2 s).

Race condition on step 3 is handled with `transaction.atomic()` + `IntegrityError` catch.

Response `200`:

```json
{
  "date": "2026-04-29",
  "title": "The Moon, Venus, and the Pleiades",
  "explanation": "...",
  "media_type": "image",
  "image_url": "https://apod.nasa.gov/apod/image/.../example.jpg",
  "hd_image_url": "https://apod.nasa.gov/apod/image/.../example_hd.jpg"
}
```

`media_type` is `"video"` for video APODs — in this case `image_url` points to the video page and `hd_image_url` may be empty.

---

### 2.7 Current Weather

```
GET /api/weather/current/?city=Kyiv
```

Requires authentication. `city` defaults to `Kyiv`.

Cache-Control: `private, max-age=600`.

Cache TTL: **30 minutes** (in PostgreSQL `WeatherCache`).

Response `200`:

```json
{
  "city": "Kyiv",
  "country": "Ukraine",
  "localtime": "2026-04-29 22:00",
  "temperature_c": 18.5,
  "feels_like_c": 17.2,
  "condition": "Partly cloudy",
  "icon": "//cdn.weatherapi.com/weather/64x64/night/116.png",
  "humidity": 62,
  "wind_kph": 14.4
}
```

Error responses:

| Status | Condition |
|--------|-----------|
| `400` | Invalid query parameters |
| `401` | Not authenticated |
| `404` | City not found (`WeatherCityNotFoundError`) |
| `503` | WeatherAPI unavailable or circuit open |

---

### 2.8 Weather Forecast

```
GET /api/weather/forecast/?city=Kyiv&days=3
```

Requires authentication.

Cache-Control: `private, max-age=3600`.

Cache TTL: **3 hours** (in PostgreSQL `WeatherCache`).

Query parameters:

| Parameter | Type | Default | Constraints | Description |
|-----------|------|---------|-------------|-------------|
| `city` | string | `Kyiv` | — | City name |
| `days` | integer | `3` | 1–7 | Forecast days |
| `weather_type` | string | — | `good`, `bad` | Filter by condition |
| `min_temp` | float | — | — | Filter days where `min_temp_c ≥ value` |
| `max_temp` | float | — | — | Filter days where `max_temp_c ≤ value` |
| `ordering` | string | `date` | see below | Sort order |

`ordering` values: `date`, `-date`, `max_temp`, `-max_temp`, `min_temp`, `-min_temp`, `rain_chance`, `-rain_chance`.

`weather_type=good`: days with `chance_of_rain ≤ 30%` and `max_temp_c ≥ 15°C`.  
`weather_type=bad`: days with `chance_of_rain ≥ 60%`.

Filters are applied **after** the cache read — the full unfiltered forecast is cached, and filters are applied in-memory. This prevents cache pollution from filtered results.

Response `200`:

```json
{
  "city": "Kyiv",
  "country": "Ukraine",
  "forecast": [
    {
      "date": "2026-04-29",
      "max_temp_c": 22.1,
      "min_temp_c": 12.3,
      "avg_temp_c": 17.0,
      "condition": "Sunny",
      "icon": "//cdn.weatherapi.com/weather/64x64/day/113.png",
      "chance_of_rain": 5
    }
  ]
}
```

---

### 2.9 City Autocomplete

```
GET /api/weather/cities/?q=par
```

Requires authentication. Minimum query length: 2 characters.

Proxies WeatherAPI `/search.json` — the API key is never exposed to the browser.

Results are cached in Redis for **5 minutes** per query string.

Response `200`:

```json
[
  { "name": "Paris", "region": "Ile-de-France", "country": "France", "label": "Paris, France" },
  { "name": "Paraná", "region": "Entre Rios", "country": "Argentina", "label": "Paraná, Argentina" }
]
```

---

### 2.10 Health Check

```
GET /health/
```

No authentication required. Used by Docker healthchecks and load balancers.

Response `200` (all healthy):

```json
{
  "status": "ok",
  "database": { "status": "ok", "latency_ms": 5 },
  "redis":    { "status": "ok", "latency_ms": 12 },
  "circuits": {
    "weather_api": "closed",
    "nasa_api":    "closed"
  }
}
```

Response `503` if database or Redis is unreachable (`"status": "degraded"`).

Circuit states: `"closed"` (normal) or `"open"` (fast-failing, upstream recovering).

---

## 3. Authentication Details

### Cookie-based flow (browser)

```
POST /api/accounts/login/
  → sets access_token cookie (15 min) + refresh_token cookie (7 days)

GET /api/weather/current/
  → browser sends access_token cookie automatically
  → CookieJWTAuthentication reads it, validates, extracts user

POST /api/accounts/token/refresh/
  → reads refresh_token cookie, issues new tokens, rotates refresh token

POST /api/accounts/logout/
  → blacklists refresh token, deletes both cookies
```

### Header-based flow (API clients / Swagger)

```
POST /api/token/  →  { "access": "...", "refresh": "..." }

GET /api/weather/current/
  Authorization: Bearer <access>

POST /api/token/refresh/  →  { "access": "..." }
```

`CookieJWTAuthentication` checks the cookie first; if absent, falls back to the `Authorization` header. Both flows work simultaneously.

### Token settings

| Setting | Value |
|---------|-------|
| Access token lifetime | 15 minutes |
| Refresh token lifetime | 7 days |
| Rotation | Enabled (old refresh blacklisted on every refresh) |
| Algorithm | HS256 |

---

## 4. Rate Limiting

DRF throttling is applied globally:

| Client type | Limit |
|-------------|-------|
| Anonymous | 30 requests / minute |
| Authenticated user | 200 requests / minute |

Exceeded limit returns `429 Too Many Requests`.

---

## 5. Background Tasks

### Celery Beat schedule

| Task | Schedule | Description |
|------|----------|-------------|
| `weather.tasks.refresh_current_weather_cache` | Every **30 min** | Refreshes current weather for top-100 recently-accessed cities |
| `weather.tasks.refresh_forecast_weather_cache` | Every **3 hours** | Refreshes forecasts for top-100 recently-accessed city/days pairs |
| `nasa.tasks.prefetch_daily_apod` | **05:05 UTC** daily | Pre-warms NASA APOD after NASA publishes at midnight ET |

### Weather cache refresh detail

- Selects top-100 cities ordered by `created_at DESC` (most recently requested first).
- Uses `ThreadPoolExecutor(max_workers=5)` for parallel fetching (~5 req/s, conservative for WeatherAPI).
- `WeatherCityNotFoundError` → logged as `skipped` (stale entry), does not count as failure.
- `WeatherClientError` → logged as `failed`, task continues remaining cities.
- Returns `{ refreshed, failed, skipped, total }`.

### NASA APOD prefetch detail

- Deletes the Redis key for today before fetching (prevents stale cache from a previous run).
- Calls `APODService.get_or_fetch_apod(today)` — if DB already has today's entry, just warms Redis; otherwise fetches from NASA.
- Scheduled at 05:05 UTC: NASA publishes at midnight ET (EDT = 04:00 UTC, EST = 05:00 UTC), so 05:05 covers both timezones with a 5-minute buffer.

---

## 6. Circuit Breaker

Both API clients (`weather/clients.py`, `nasa/clients.py`) use `isp.circuit_breaker.CircuitBreaker`.

State is stored in Redis and shared across all Django workers and Celery processes.

| Parameter | Value |
|-----------|-------|
| Failure threshold | 5 consecutive errors |
| Recovery timeout | 60 seconds |
| State storage | Redis (TTL-based keys) |

State transitions:

```
CLOSED  →  (5 network/5xx failures)  →  OPEN
OPEN    →  (60s TTL expires)          →  HALF-OPEN (implicit)
HALF-OPEN  →  success                 →  CLOSED
HALF-OPEN  →  failure                 →  OPEN
```

**4xx responses do not trip the circuit.** A wrong city name is a caller error — the API is healthy.

When the circuit is open, all calls to the affected API return immediately with `503` and the message:  
`"Weather API is temporarily unavailable. Please try again shortly."`

---

## 7. Request Correlation ID

Every request is assigned a UUID correlation ID via `RequestIDMiddleware` (first in the middleware stack).

- If the client sends `X-Request-ID` header (e.g. upstream load balancer), that value is reused.
- Otherwise a new UUID is generated.
- The ID is echoed back in the response `X-Request-ID` header.
- `RequestIDLogFilter` injects the ID into every log record.

Log format:

```
{asctime} {levelname} [{request_id}] {logger_name}: {message}
```

Example:

```
2026-04-29 20:37:06 WARNING [b94cf77c-9d6f-4fa4-9d9a-2b99b2b0512b] weather.clients: Circuit breaker [weather_api] OPENED after 5 consecutive failures
```

---

## 8. Full Request Flow Example

### First weather request (cold cache)

```
Browser
  │  POST /api/accounts/login/  { username, password }
  │◄─ 200  set-cookie: access_token, refresh_token
  │
  │  GET /api/weather/current/?city=London
  │      Cookie: access_token=<jwt>
  │
  │  Django middleware: assign X-Request-ID
  │  CookieJWTAuthentication: validate JWT → user OK
  │  WeatherService.get_current_weather("London")
  │    → WeatherRepository: no fresh cache in DB
  │    → WeatherClient._get("/current.json", ...)
  │        → circuit breaker: CLOSED → proceed
  │        → HTTP GET weatherapi.com
  │        → 200 OK → record_success()
  │    → normalize data
  │    → WeatherRepository.save_cache("london", "current", 1, data)
  │◄─ 200  { city, temperature_c, ... }
  │
  │  (30 min later — Celery Beat fires)
  │  refresh_current_weather_cache task
  │    → top-100 cities from WeatherCache
  │    → ThreadPoolExecutor(5 workers) parallel refresh
  │    → WeatherCache.created_at updated
```

### Subsequent request (warm cache)

```
  GET /api/weather/current/?city=London
    → WeatherService: fresh cache found in DB (< 30 min)
    → return cached data immediately
    → no external API call
```
