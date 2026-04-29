from django.utils import timezone
from django.views.decorators.cache import cache_control
from django.utils.decorators import method_decorator
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import APIException
from rest_framework.response import Response
from rest_framework.views import APIView

from .clients import NASAClientError, NASAClientRequestError
from .serializers import APODQuerySerializer, NasaPictureOfTheDaySerializer
from .services import APODService
from rest_framework.permissions import IsAuthenticated

class NASAServiceUnavailable(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_detail = 'NASA APOD API is unavailable.'
    default_code = 'nasa_service_unavailable'


class NASARequestError(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_detail = 'NASA APOD request is invalid.'
    default_code = 'nasa_request_error'


@method_decorator(cache_control(private=True, max_age=3600), name='dispatch')
class NasaPictureOfTheDayView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=['NASA'],
        summary='Get NASA astronomy picture of the day',
        description='Returns cached or fetched NASA APOD data for the requested date. Defaults to today.',
        parameters=[APODQuerySerializer],
        responses={200: NasaPictureOfTheDaySerializer},
    )
    def get(self, request):
        target_date = self._get_target_date(request)

        service = APODService()
        try:
            picture = service.get_or_fetch_apod(target_date)
        except NASAClientRequestError as exc:
            raise NASARequestError(str(exc)) from exc
        except NASAClientError as exc:
            raise NASAServiceUnavailable(str(exc)) from exc

        serializer = NasaPictureOfTheDaySerializer(picture)
        return Response(serializer.data, status=status.HTTP_200_OK)

    def _get_target_date(self, request):
        serializer = APODQuerySerializer(data=request.query_params)
        serializer.is_valid(raise_exception=True)
        return serializer.validated_data.get('date') or timezone.localdate()
