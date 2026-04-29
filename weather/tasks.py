import logging
from concurrent.futures import ThreadPoolExecutor, as_completed

from celery import shared_task

from .clients import WeatherClientError, WeatherCityNotFoundError
from .models import WeatherCache
from .services import WeatherService

logger = logging.getLogger(__name__)

_MAX_CITIES = 100
_MAX_WORKERS = 5


def _refresh_current(city: str) -> tuple[str, str]:
    try:
        WeatherService().refresh_current_weather(city)
        return city, 'ok'
    except WeatherCityNotFoundError:
        return city, 'city_not_found'
    except WeatherClientError as exc:
        return city, str(exc)


def _refresh_forecast(city: str, days: int) -> tuple[str, int, str]:
    try:
        WeatherService().refresh_forecast(city, days)
        return city, days, 'ok'
    except WeatherCityNotFoundError:
        return city, days, 'city_not_found'
    except WeatherClientError as exc:
        return city, days, str(exc)


@shared_task
def refresh_current_weather_cache():
    cities = list(
        WeatherCache.objects
        .filter(cache_type='current')
        .order_by('-created_at')
        .values_list('city', flat=True)[:_MAX_CITIES]
    )

    refreshed = failed = skipped = 0

    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
        futures = {pool.submit(_refresh_current, city): city for city in cities}
        for future in as_completed(futures):
            city, status = future.result()
            if status == 'ok':
                refreshed += 1
            elif status == 'city_not_found':
                skipped += 1
                logger.debug('Skipped stale city (not found): %s', city)
            else:
                failed += 1
                logger.warning('Failed to refresh current weather for %s: %s', city, status)

    logger.info('refresh_current_weather_cache: refreshed=%d failed=%d skipped=%d / %d',
                refreshed, failed, skipped, len(cities))
    return {'refreshed': refreshed, 'failed': failed, 'skipped': skipped, 'total': len(cities)}


@shared_task
def refresh_forecast_weather_cache():
    entries = list(
        WeatherCache.objects
        .filter(cache_type='forecast')
        .order_by('-created_at')
        .values_list('city', 'days')[:_MAX_CITIES]
    )

    refreshed = failed = skipped = 0

    with ThreadPoolExecutor(max_workers=_MAX_WORKERS) as pool:
        futures = {
            pool.submit(_refresh_forecast, city, days): (city, days)
            for city, days in entries
        }
        for future in as_completed(futures):
            city, days, status = future.result()
            if status == 'ok':
                refreshed += 1
            elif status == 'city_not_found':
                skipped += 1
                logger.debug('Skipped stale forecast entry (not found): %s %d days', city, days)
            else:
                failed += 1
                logger.warning('Failed to refresh forecast for %s (%d days): %s', city, days, status)

    logger.info('refresh_forecast_weather_cache: refreshed=%d failed=%d skipped=%d / %d',
                refreshed, failed, skipped, len(entries))
    return {'refreshed': refreshed, 'failed': failed, 'skipped': skipped, 'total': len(entries)}
