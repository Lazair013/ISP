from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from .models import WeatherCache
from .services import WeatherService


class FakeWeatherClient:
    def get_current_weather(self, city):
        return {
            'location': {
                'name': city,
                'country': 'Ukraine',
                'localtime': '2026-04-29 12:00',
            },
            'current': {
                'temp_c': 18.5,
                'feelslike_c': 17.8,
                'condition': {
                    'text': 'Sunny',
                    'icon': '//cdn.weatherapi.com/weather/64x64/day/113.png',
                },
                'humidity': 55,
                'wind_kph': 12.3,
            },
        }

    def get_forecast(self, city, days):
        return {
            'location': {
                'name': city,
                'country': 'Ukraine',
            },
            'forecast': {
                'forecastday': [
                    {
                        'date': '2026-04-29',
                        'day': {
                            'maxtemp_c': 20,
                            'mintemp_c': 10,
                            'avgtemp_c': 15,
                            'condition': {
                                'text': 'Sunny',
                                'icon': '//cdn.weatherapi.com/weather/64x64/day/113.png',
                            },
                            'daily_chance_of_rain': 5,
                        },
                    }
                ]
            },
        }


class WeatherServiceTests(TestCase):
    def test_current_weather_is_saved_to_cache(self):
        service = WeatherService(client=FakeWeatherClient())
        data = service.get_current_weather('Kyiv')

        self.assertEqual(data['city'], 'Kyiv')
        self.assertEqual(data['temperature_c'], 18.5)

        cache = WeatherCache.objects.get(city='kyiv', cache_type='current', days=1)
        self.assertEqual(cache.data['city'], 'Kyiv')
        self.assertEqual(cache.data['condition'], 'Sunny')

    def test_current_weather_uses_fresh_cache(self):
        WeatherCache.objects.create(
            city='kyiv',
            cache_type='current',
            days=1,
            data={
                'city': 'Kyiv',
                'country': 'Ukraine',
                'localtime': 'cached',
                'temperature_c': 99,
                'feels_like_c': 99,
                'condition': 'Cached',
                'icon': '',
                'humidity': 1,
                'wind_kph': 1,
            },
            created_at=timezone.now(),
        )

        service = WeatherService(client=FakeWeatherClient())
        data = service.get_current_weather('Kyiv')

        self.assertEqual(data['temperature_c'], 99)
        self.assertEqual(data['condition'], 'Cached')

    def test_forecast_is_saved_to_cache(self):
        service = WeatherService(client=FakeWeatherClient())
        data = service.get_forecast('Kyiv', 3)

        self.assertEqual(data['city'], 'Kyiv')
        self.assertEqual(len(data['forecast']), 1)

        cache = WeatherCache.objects.get(city='kyiv', cache_type='forecast', days=3)
        self.assertEqual(cache.data['forecast'][0]['condition'], 'Sunny')

    def test_get_forecast_does_not_mutate_cached_data(self):
        """Applying filters must not mutate the data stored in cache."""
        service = WeatherService(client=FakeWeatherClient())
        service.get_forecast('Kyiv', 3)

        cache = WeatherCache.objects.get(city='kyiv', cache_type='forecast', days=3)
        original_forecast = list(cache.data['forecast'])

        service.get_forecast('Kyiv', 3, filters={'weather_type': 'bad'})

        cache.refresh_from_db()
        self.assertEqual(cache.data['forecast'], original_forecast)


class WeatherAPITests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='testuser', password='testpass123')
        self.client.force_authenticate(user=self.user)

    def test_current_weather_endpoint_requires_authentication(self):
        unauthenticated = APIClient()
        response = unauthenticated.get('/api/weather/current/?city=Kyiv')
        self.assertEqual(response.status_code, 401)

    def test_current_weather_endpoint_returns_cached_data(self):
        WeatherCache.objects.create(
            city='kyiv',
            cache_type='current',
            days=1,
            data={
                'city': 'Kyiv',
                'country': 'Ukraine',
                'localtime': '2026-04-29 12:00',
                'temperature_c': 18.5,
                'feels_like_c': 17.8,
                'condition': 'Sunny',
                'icon': '',
                'humidity': 55,
                'wind_kph': 12.3,
            },
            created_at=timezone.now(),
        )

        response = self.client.get('/api/weather/current/?city=Kyiv')

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['city'], 'Kyiv')
        self.assertEqual(response.data['temperature_c'], 18.5)

    def test_forecast_endpoint_rejects_invalid_days(self):
        response = self.client.get('/api/weather/forecast/?city=Kyiv&days=20')
        self.assertEqual(response.status_code, 400)
