from django.core.cache import cache
from django.utils.decorators import method_decorator
from django.views.decorators.cache import cache_control
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from .clients import WeatherClient, WeatherClientError, WeatherCityNotFoundError
from .serializers import (
    CitySearchResponseSerializer,
    CurrentWeatherResponseSerializer,
    WeatherForecastResponseSerializer,
    WeatherQuerySerializer,
)
from .services import WeatherService
from rest_framework.permissions import IsAuthenticated


class WeatherServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = "Weather API is unavailable."
    default_code = "weather_service_unavailable"


class WeatherCityNotFound(APIException):
    status_code = status.HTTP_404_NOT_FOUND
    default_detail = "City not found."
    default_code = "weather_city_not_found"


class CitiesSearchView(APIView):
    """Proxy for WeatherAPI autocomplete search — hides the API key from the client."""

    permission_classes = [IsAuthenticated]
    _CACHE_TTL = 300  # 5 minutes

    @extend_schema(
        tags=['Weather'],
        summary='Search cities',
        description='Returns matching cities from WeatherAPI autocomplete (proxied).',
        parameters=[OpenApiParameter(name='q', description='Search query (min 2 chars).', required=True, type=str)],
        responses={200: CitySearchResponseSerializer(many=True)},
    )
    def get(self, request):
        q = request.query_params.get('q', '').strip()
        if len(q) < 2:
            return Response([], status=status.HTTP_200_OK)

        cache_key = f'weather_cities_{q.lower()}'
        results = cache.get(cache_key)
        if results is None:
            try:
                raw = WeatherClient().search_cities(q)
            except WeatherCityNotFoundError:
                raw = []
            except WeatherClientError as exc:
                raise WeatherServiceUnavailable(str(exc)) from exc

            results = [
                {
                    'name': item['name'],
                    'region': item.get('region', ''),
                    'country': item['country'],
                    'label': f"{item['name']}, {item['country']}",
                }
                for item in raw
            ]
            cache.set(cache_key, results, self._CACHE_TTL)

        return Response(results, status=status.HTTP_200_OK)


@method_decorator(cache_control(private=True, max_age=600), name='dispatch')
class CurrentWeatherView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Weather'],
        summary='Get current weather',
        description='Returns current weather data for a city. Defaults to Kyiv.',
        parameters=[
            OpenApiParameter(
                name='city',
                description='City name.',
                required=False,
                type=str,
                default='Kyiv',
            ),
        ],
        responses={200: CurrentWeatherResponseSerializer},
    )
    def get(self, request):
        serializer = WeatherQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        city = serializer.validated_data["city"]

        try:
            data = WeatherService().get_current_weather(city)
        except WeatherCityNotFoundError as exc:
            raise WeatherCityNotFound(str(exc)) from exc
        except WeatherClientError as exc:
            raise WeatherServiceUnavailable(str(exc)) from exc

        return Response(data, status=status.HTTP_200_OK)


@method_decorator(cache_control(private=True, max_age=3600), name='dispatch')
class WeatherForecastView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['Weather'],
        summary='Get weather forecast',
        description='Returns a weather forecast for a city with optional filtering and ordering.',
        parameters=[WeatherQuerySerializer],
        responses={200: WeatherForecastResponseSerializer},
    )
    def get(self, request):
        serializer = WeatherQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)

        city = serializer.validated_data['city']
        days = serializer.validated_data['days']

        filters = {
            'weather_type': serializer.validated_data.get('weather_type'),
            'min_temp': serializer.validated_data.get('min_temp'),
            'max_temp': serializer.validated_data.get('max_temp'),
            'ordering': serializer.validated_data.get('ordering'),
        }

        try:
            data = WeatherService().get_forecast(city, days, filters)
        except WeatherCityNotFoundError as exc:
            raise WeatherCityNotFound(str(exc)) from exc
        except WeatherClientError as exc:
            raise WeatherServiceUnavailable(str(exc)) from exc

        return Response(data, status=status.HTTP_200_OK)
