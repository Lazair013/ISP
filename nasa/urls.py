from django.urls import path

from .views import NasaPictureOfTheDayView


urlpatterns = [
    path('apod/', NasaPictureOfTheDayView.as_view(), name='nasa-apod'),
]
