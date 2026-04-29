from rest_framework import serializers


class WeatherQuerySerializer(serializers.Serializer):
    city = serializers.CharField(required=False, default="Kyiv", max_length=100)
    days = serializers.IntegerField(required=False, default=3, min_value=1, max_value=7)

    weather_type = serializers.ChoiceField(
        required=False,
        choices=['good', 'bad']
    )

    min_temp = serializers.FloatField(required=False)
    max_temp = serializers.FloatField(required=False)

    ordering = serializers.ChoiceField(
        required=False,
        default='date',
        choices=[
            'date',
            '-date',
            'max_temp',
            '-max_temp',
            'min_temp',
            '-min_temp',
            'rain_chance',
            '-rain_chance',
        ]
    )


class CurrentWeatherResponseSerializer(serializers.Serializer):
    city = serializers.CharField()
    country = serializers.CharField()
    localtime = serializers.CharField()
    temperature_c = serializers.FloatField()
    feels_like_c = serializers.FloatField()
    condition = serializers.CharField()
    icon = serializers.CharField()
    humidity = serializers.IntegerField()
    wind_kph = serializers.FloatField()


class ForecastItemSerializer(serializers.Serializer):
    date = serializers.DateField()
    max_temp_c = serializers.FloatField()
    min_temp_c = serializers.FloatField()
    avg_temp_c = serializers.FloatField()
    condition = serializers.CharField()
    icon = serializers.CharField()
    chance_of_rain = serializers.IntegerField()


class WeatherForecastResponseSerializer(serializers.Serializer):
    city = serializers.CharField()
    country = serializers.CharField()
    forecast = ForecastItemSerializer(many=True)


class CitySearchResponseSerializer(serializers.Serializer):
    name = serializers.CharField()
    region = serializers.CharField(allow_blank=True)
    country = serializers.CharField()
    label = serializers.CharField()
