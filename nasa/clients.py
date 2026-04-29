import requests
from django.conf import settings

from isp.circuit_breaker import CircuitBreaker

_circuit = CircuitBreaker('nasa_api', failure_threshold=5, recovery_timeout=60)


class NASAClientError(Exception):
    pass


class NASAClientRequestError(NASAClientError):
    pass


class NASAClient:
    BASE_URL = "https://api.nasa.gov/planetary/apod"
    TIMEOUT_SECONDS = 10

    def __init__(self, api_key=None, session=None):
        self.api_key = api_key or settings.NASA_API_KEY
        self.session = session or requests.Session()

    def get_apod_data(self, date=None):
        if _circuit.is_open():
            raise NASAClientError(
                'NASA API is temporarily unavailable. Please try again shortly.'
            )

        params = {"api_key": self.api_key}
        if date:
            params["date"] = date

        try:
            response = self.session.get(self.BASE_URL, params=params, timeout=self.TIMEOUT_SECONDS)
        except requests.RequestException as exc:
            _circuit.record_failure()
            raise NASAClientError("NASA APOD API is unavailable.") from exc

        if 400 <= response.status_code < 500:
            try:
                msg = response.json().get("msg") or response.json().get("error", {}).get("message")
            except Exception:
                msg = f"NASA APOD request failed (HTTP {response.status_code})."
            raise NASAClientRequestError(msg)

        try:
            response.raise_for_status()
        except requests.HTTPError as exc:
            _circuit.record_failure()
            raise NASAClientError("NASA APOD API is unavailable.") from exc

        try:
            data = response.json()
        except ValueError as exc:
            raise NASAClientError("NASA APOD API returned an invalid response.") from exc

        _circuit.record_success()
        return data
