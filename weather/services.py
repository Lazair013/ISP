from .filters import ForecastFilter
from .clients import WeatherClient
from .models import WeatherCache

from django.utils import timezone
from datetime import timedelta


class WeatherRepository:
    model = WeatherCache

    def get_fresh_cache(self, city, cache_type, days, ttl_minutes):
        min_created_at = timezone.now() - timedelta(minutes=ttl_minutes)
        return self.model.objects.filter(
            city__iexact=city,
            cache_type=cache_type,
            days=days,
            created_at__gte=min_created_at,
        ).first()

    def save_cache(self, city, cache_type, days, data):
        obj, _ = self.model.objects.update_or_create(
            city=city.lower(),
            cache_type=cache_type,
            days=days,
            defaults={
                'data': data,
                'created_at': timezone.now(),
            },
        )
        return obj

    refresh_cache = save_cache


class WeatherService:
    CURRENT_TTL_MINUTES = 30
    FORECAST_TTL_MINUTES = 180

    def __init__(self, client=None, repository=None):
        self.client = client or WeatherClient()
        self.repository = repository or WeatherRepository()

    def get_current_weather(self, city):
        cached = self.repository.get_fresh_cache(
            city=city,
            cache_type='current',
            days=1,
            ttl_minutes=self.CURRENT_TTL_MINUTES,
        )
        if cached:
            return cached.data

        raw = self.client.get_current_weather(city)
        data = self._normalize_current(raw)
        self.repository.save_cache(city, 'current', 1, data)
        return data

    def refresh_current_weather(self, city):
        raw = self.client.get_current_weather(city)
        data = self._normalize_current(raw)
        self.repository.refresh_cache(city, 'current', 1, data)
        return data

    def get_forecast(self, city, days, filters=None):
        cached = self.repository.get_fresh_cache(
            city=city,
            cache_type='forecast',
            days=days,
            ttl_minutes=self.FORECAST_TTL_MINUTES,
        )
        if cached:
            data = {**cached.data, 'forecast': list(cached.data['forecast'])}
            data['forecast'] = ForecastFilter(data['forecast'], filters).apply()
            return data

        raw = self.client.get_forecast(city, days)
        data = self._normalize_forecast(raw)
        self.repository.save_cache(city, 'forecast', days, data)

        filtered = {**data, 'forecast': ForecastFilter(list(data['forecast']), filters).apply()}
        return filtered

    def refresh_forecast(self, city, days):
        raw = self.client.get_forecast(city, days)
        data = self._normalize_forecast(raw)
        self.repository.refresh_cache(city, 'forecast', days, data)
        return data

    @staticmethod
    def _normalize_current(raw):
        return {
            'city': raw['location']['name'],
            'country': raw['location']['country'],
            'localtime': raw['location']['localtime'],
            'temperature_c': raw['current']['temp_c'],
            'feels_like_c': raw['current']['feelslike_c'],
            'condition': raw['current']['condition']['text'],
            'icon': raw['current']['condition']['icon'],
            'humidity': raw['current']['humidity'],
            'wind_kph': raw['current']['wind_kph'],
        }

    @staticmethod
    def _normalize_forecast(raw):
        return {
            'city': raw['location']['name'],
            'country': raw['location']['country'],
            'forecast': [
                {
                    'date': day['date'],
                    'max_temp_c': day['day']['maxtemp_c'],
                    'min_temp_c': day['day']['mintemp_c'],
                    'avg_temp_c': day['day']['avgtemp_c'],
                    'condition': day['day']['condition']['text'],
                    'icon': day['day']['condition']['icon'],
                    'chance_of_rain': day['day']['daily_chance_of_rain'],
                }
                for day in raw['forecast']['forecastday']
            ],
        }
