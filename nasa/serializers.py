from django.utils import timezone
from rest_framework import serializers

from .models import NasaPictureOfTheDay


class APODQuerySerializer(serializers.Serializer):
    date = serializers.DateField(required=False)

    def validate_date(self, value):
        if value > timezone.localdate():
            raise serializers.ValidationError('Date cannot be in the future.')
        return value


class NasaPictureOfTheDaySerializer(serializers.ModelSerializer):
    class Meta:
        model = NasaPictureOfTheDay
        fields = [
            'date',
            'title',
            'explanation',
            'media_type',
            'image_url',
            'hd_image_url',
        ]
