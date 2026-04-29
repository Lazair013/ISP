from django.db import models
from django.utils import timezone


class WeatherCache(models.Model):
    city = models.CharField(max_length=100)
    cache_type = models.CharField(max_length=20)
    days = models.PositiveSmallIntegerField(default=1)
    data = models.JSONField()
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        unique_together = ('city', 'cache_type', 'days')

    def __str__(self):
        return f'{self.city} - {self.cache_type}'
