class ForecastFilter:
    GOOD_RAIN_LIMIT = 30
    GOOD_MIN_TEMP = 15
    BAD_RAIN_LIMIT = 60

    def __init__(self, forecast_items, params):
        self.forecast_items = forecast_items
        self.params = params or {}

    def apply(self):
        items = list(self.forecast_items)

        items = self.filter_by_weather_type(items)
        items = self.filter_by_min_temp(items)
        items = self.filter_by_max_temp(items)
        items = self.apply_ordering(items)

        return items

    def filter_by_weather_type(self, items):
        weather_type = self.params.get('weather_type')

        if weather_type == 'good':
            return [
                day for day in items
                if day['chance_of_rain'] <= self.GOOD_RAIN_LIMIT
                and day['max_temp_c'] >= self.GOOD_MIN_TEMP
            ]

        if weather_type == 'bad':
            return [
                day for day in items
                if day['chance_of_rain'] >= self.BAD_RAIN_LIMIT
            ]

        return items

    def filter_by_min_temp(self, items):
        min_temp = self.params.get('min_temp')

        if min_temp is None:
            return items

        return [
            day for day in items
            if day['min_temp_c'] >= min_temp
        ]

    def filter_by_max_temp(self, items):
        max_temp = self.params.get('max_temp')

        if max_temp is None:
            return items

        return [
            day for day in items
            if day['max_temp_c'] <= max_temp
        ]

    def apply_ordering(self, items):
        ordering = self.params.get('ordering') or 'date'

        reverse = ordering.startswith('-')
        field = ordering[1:] if reverse else ordering

        sort_fields = {
            'date': 'date',
            'max_temp': 'max_temp_c',
            'min_temp': 'min_temp_c',
            'rain_chance': 'chance_of_rain',
        }

        sort_field = sort_fields.get(field, 'date')

        return sorted(items, key=lambda day: day[sort_field], reverse=reverse)