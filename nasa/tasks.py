import logging

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone

from .clients import NASAClientError
from .services import APODService

logger = logging.getLogger(__name__)


@shared_task
def prefetch_daily_apod():
    today = timezone.localdate()
    cache_key = f'nasa_apod_{today.isoformat()}'

    cache.delete(cache_key)

    try:
        picture = APODService().get_or_fetch_apod(today)
        logger.info('APOD prefetched: %s (%s)', picture.title, today)
        return {'status': 'ok', 'date': today.isoformat(), 'title': picture.title}
    except NASAClientError as exc:
        logger.error('APOD prefetch failed for %s: %s', today, exc)
        return {'status': 'error', 'date': today.isoformat(), 'error': str(exc)}
