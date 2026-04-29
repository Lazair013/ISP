from django.contrib import admin

from .models import NasaPictureOfTheDay


@admin.register(NasaPictureOfTheDay)
class NasaPictureOfTheDayAdmin(admin.ModelAdmin):
    list_display = ('date', 'title', 'explanation', 'hd_image_url')
    search_fields = ('title', 'date')
    list_filter = ('title', 'date')
