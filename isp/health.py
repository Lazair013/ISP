import time

from django.core.cache import cache
from django.db import OperationalError, connection
from django.http import JsonResponse

from isp.circuit_breaker import CircuitBreaker

_CIRCUIT_BREAKERS = [
    CircuitBreaker('weather_api'),
    CircuitBreaker('nasa_api'),
]


def _check_database() -> dict:
    start = time.monotonic()
    try:
        with connection.cursor() as cursor:
            cursor.execute('SELECT 1')
        return {'status': 'ok', 'latency_ms': _ms(start)}
    except OperationalError as exc:
        return {'status': 'error', 'error': str(exc), 'latency_ms': _ms(start)}


def _check_redis() -> dict:
    start = time.monotonic()
    try:
        cache.set('health:probe', 'ok', timeout=5)
        value = cache.get('health:probe')
        if value != 'ok':
            raise ValueError('Round-trip value mismatch')
        return {'status': 'ok', 'latency_ms': _ms(start)}
    except Exception as exc:
        return {'status': 'error', 'error': str(exc), 'latency_ms': _ms(start)}


def _check_circuits() -> dict:
    return {cb.name: cb.status() for cb in _CIRCUIT_BREAKERS}


def _ms(start: float) -> int:
    return round((time.monotonic() - start) * 1000)


def health(request):
    checks = {
        'database': _check_database(),
        'redis':    _check_redis(),
        'circuits': _check_circuits(),
    }

    degraded = any(
        v.get('status') == 'error'
        for k, v in checks.items()
        if isinstance(v, dict) and k != 'circuits'
    )

    status_code = 503 if degraded else 200
    return JsonResponse(
        {'status': 'degraded' if degraded else 'ok', **checks},
        status=status_code,
    )
