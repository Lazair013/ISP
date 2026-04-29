from django.contrib import admin

from .models import WeatherCache


@admin.register(WeatherCache)
class WeatherCacheAdmin(admin.ModelAdmin):
    list_display = ('city', 'cache_type', 'days', 'created_at')
    list_filter = ('cache_type', 'days', 'created_at')
    search_fields = ('city',)
    readonly_fields = ('city', 'cache_type', 'days', 'data', 'created_at')