from django.urls import path

from .views import CitiesSearchView, CurrentWeatherView, WeatherForecastView


urlpatterns = [
    path("current/", CurrentWeatherView.as_view(), name="weather-current"),
    path("forecast/", WeatherForecastView.as_view(), name="weather-forecast"),
    path("cities/", CitiesSearchView.as_view(), name="weather-cities"),
]