from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.utils import timezone
from requests import HTTPError
from rest_framework.test import APIClient
from unittest.mock import patch

from .clients import NASAClient, NASAClientRequestError
from .models import NasaPictureOfTheDay
from .services import APODService

_DUMMY_CACHE = {
    'default': {'BACKEND': 'django.core.cache.backends.dummy.DummyCache'},
}


class FakeNASAClient:
    def get_apod_data(self, date=None):
        return {
            'date': str(date),
            'title': 'Test NASA Image',
            'explanation': 'Test explanation',
            'hdurl': 'https://example.com/test-image.jpg',
        }


class FakeResponse:
    def __init__(self, status_code, payload=None):
        self.status_code = status_code
        self.payload = payload or {}

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise HTTPError()


class FakeSession:
    def __init__(self, response):
        self.response = response

    def get(self, *args, **kwargs):
        return self.response


class NASAClientTests(TestCase):
    def test_4xx_does_not_record_circuit_failure(self):
        response = FakeResponse(400, {'msg': 'Date must be today or earlier.'})
        client = NASAClient(api_key='test-key', session=FakeSession(response))

        with patch('nasa.clients._circuit.record_failure') as record_failure:
            with self.assertRaises(NASAClientRequestError):
                client.get_apod_data(date='2999-01-01')

        record_failure.assert_not_called()


@override_settings(CACHES=_DUMMY_CACHE)
class APODServiceTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_apod_is_saved_to_database(self):
        service = APODService(client=FakeNASAClient())
        target_date = timezone.localdate()
        picture = service.get_or_fetch_apod(target_date)

        self.assertEqual(picture.title, 'Test NASA Image')
        self.assertEqual(picture.hd_image_url, 'https://example.com/test-image.jpg')
        self.assertTrue(NasaPictureOfTheDay.objects.filter(date=target_date).exists())

    def test_apod_uses_cached_picture(self):
        target_date = timezone.localdate()
        NasaPictureOfTheDay.objects.create(
            date=target_date,
            title='Cached image',
            explanation='Cached explanation',
            hd_image_url='https://example.com/cached.jpg',
        )

        service = APODService(client=FakeNASAClient())
        picture = service.get_or_fetch_apod(target_date)

        self.assertEqual(picture.title, 'Cached image')
        self.assertEqual(picture.hd_image_url, 'https://example.com/cached.jpg')


@override_settings(CACHES=_DUMMY_CACHE)
class APODAPITests(TestCase):
    def setUp(self):
        cache.clear()
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='testpass123')
        self.client.force_authenticate(user=self.user)

    def test_apod_endpoint_requires_authentication(self):
        unauthenticated = APIClient()
        response = unauthenticated.get('/api/nasa/apod/')
        self.assertEqual(response.status_code, 401)

    def test_apod_endpoint_returns_cached_picture(self):
        target_date = timezone.localdate()
        NasaPictureOfTheDay.objects.create(
            date=target_date,
            title='Cached image',
            explanation='Cached explanation',
            hd_image_url='https://example.com/cached.jpg',
        )

        response = self.client.get('/api/nasa/apod/')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['title'], 'Cached image')
        self.assertEqual(response.data['hd_image_url'], 'https://example.com/cached.jpg')

    def test_apod_endpoint_rejects_future_date(self):
        future_date = timezone.localdate() + timezone.timedelta(days=1)
        response = self.client.get(f'/api/nasa/apod/?date={future_date}')
        self.assertEqual(response.status_code, 400)
