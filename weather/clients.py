import requests
from django.conf import settings

from isp.circuit_breaker import CircuitBreaker

_circuit = CircuitBreaker('weather_api', failure_threshold=5, recovery_timeout=60)


class WeatherClientError(Exception):
    pass


class WeatherCityNotFoundError(WeatherClientError):
    pass


class WeatherClient:
    BASE_URL = "https://api.weatherapi.com/v1"
    TIMEOUT_SECONDS = 10

    def __init__(self, api_key=None, session=None):
        self.api_key = api_key or settings.WEATHER_API_KEY
        self.session = session or requests.Session()

    def get_current_weather(self, city):
        return self._get("/current.json", {"q": city, "aqi": "no"})

    def get_forecast(self, city, days=3):
        return self._get("/forecast.json", {"q": city, "days": days, "aqi": "no", "alerts": "no"})

    def search_cities(self, query):
        return self._get("/search.json", {"q": query})

    def _get(self, endpoint, params):
        if _circuit.is_open():
            raise WeatherClientError(
                'Weather API is temporarily unavailable. Please try again shortly.'
            )

        params["key"] = self.api_key

        try:
            response = self.session.get(
                f"{self.BASE_URL}{endpoint}",
                params=params,
                timeout=self.TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            _circuit.record_failure()
            raise WeatherClientError("Weather API is unavailable.") from exc

        if 400 <= response.status_code < 500:
            try:
                msg = response.json()["error"]["message"]
            except Exception:
                msg = f"City not found (HTTP {response.status_code})."
            raise WeatherCityNotFoundError(msg)

        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            _circuit.record_failure()
            raise WeatherClientError("Weather API is unavailable.") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise WeatherClientError("Weather API returned an invalid response.") from exc

        _circuit.record_success()
        return data
