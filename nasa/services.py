from django.core.cache import cache
from django.db import IntegrityError, transaction

from .clients import NASAClient
from .models import NasaPictureOfTheDay

_CACHE_TTL = 60 * 60 * 12


class NasaPictureRepository:
    model = NasaPictureOfTheDay

    def get_by_date(self, target_date):
        return self.model.objects.filter(date=target_date).first()

    def create_from_apod(self, data):
        return self.model.objects.create(
            date=data['date'],
            title=data['title'],
            explanation=data['explanation'],
            media_type=data.get('media_type', 'image'),
            image_url=data.get('url', ''),
            hd_image_url=data.get('hdurl', ''),
        )


class APODService:
    def __init__(self, client=None, repository=None):
        self.client = client or NASAClient()
        self.repository = repository or NasaPictureRepository()

    def get_or_fetch_apod(self, target_date):
        cache_key = f'nasa_apod_{target_date.isoformat()}'

        picture = cache.get(cache_key)
        if picture is not None:
            return picture

        picture = self.repository.get_by_date(target_date)
        if picture:
            cache.set(cache_key, picture, _CACHE_TTL)
            return picture

        apod_data = self.client.get_apod_data(date=target_date.isoformat())
        try:
            with transaction.atomic():
                picture = self.repository.create_from_apod(apod_data)
        except IntegrityError:
            picture = self.repository.get_by_date(target_date)

        cache.set(cache_key, picture, _CACHE_TTL)
        return picture
