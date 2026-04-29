from django.conf import settings
from drf_spectacular.utils import extend_schema
from rest_framework import generics, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import DetailResponseSerializer, LoginSerializer, RegisterSerializer

_ACCESS_COOKIE = 'access_token'
_REFRESH_COOKIE = 'refresh_token'


def _cookie_kwargs(max_age):
    return {
        'max_age': max_age,
        'httponly': True,
        'samesite': 'Strict',
        'secure': getattr(settings, 'COOKIE_SECURE', False),
    }


def _set_auth_cookies(response, access_token, refresh_token):
    access_lifetime = settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME']
    refresh_lifetime = settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME']
    response.set_cookie(_ACCESS_COOKIE, access_token, **_cookie_kwargs(int(access_lifetime.total_seconds())))
    response.set_cookie(_REFRESH_COOKIE, refresh_token, **_cookie_kwargs(int(refresh_lifetime.total_seconds())))


def _clear_auth_cookies(response):
    response.delete_cookie(_ACCESS_COOKIE, samesite='Strict')
    response.delete_cookie(_REFRESH_COOKIE, samesite='Strict')


@extend_schema(
    tags=['Accounts'],
    summary='Register a new user',
    description='Creates a user account with username and password.',
    request=RegisterSerializer,
    responses={201: RegisterSerializer},
)
class RegisterView(generics.CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]


@extend_schema(
    tags=['Accounts'],
    summary='Login',
    description='Authenticates the user and sets httpOnly JWT cookies.',
    request=LoginSerializer,
    responses={200: DetailResponseSerializer},
)
class LoginView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = LoginSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data['user']
        refresh = RefreshToken.for_user(user)

        response = Response({'detail': 'Login successful.'})
        _set_auth_cookies(response, str(refresh.access_token), str(refresh))
        return response


@extend_schema(
    tags=['Accounts'],
    summary='Logout',
    description='Blacklists the refresh token and clears JWT cookies.',
    request=None,
    responses={200: DetailResponseSerializer},
)
class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        refresh_token = request.COOKIES.get(_REFRESH_COOKIE)
        if refresh_token:
            try:
                RefreshToken(refresh_token).blacklist()
            except TokenError:
                pass

        response = Response({'detail': 'Logout successful.'})
        _clear_auth_cookies(response)
        return response


@extend_schema(
    tags=['Accounts'],
    summary='Refresh access token',
    description='Issues a new access token (and rotated refresh token) using the httpOnly refresh cookie.',
    request=None,
    responses={200: DetailResponseSerializer},
)
class TokenRefreshCookieView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        refresh_token = request.COOKIES.get(_REFRESH_COOKIE)
        if not refresh_token:
            return Response(
                {'detail': 'Refresh token not provided.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = TokenRefreshSerializer(data={'refresh': refresh_token})
        try:
            serializer.is_valid(raise_exception=True)
        except (TokenError, InvalidToken):
            response = Response(
                {'detail': 'Token expired or invalid.'},
                status=status.HTTP_401_UNAUTHORIZED,
            )
            _clear_auth_cookies(response)
            return response

        response = Response({'detail': 'Token refreshed.'})
        access = serializer.validated_data['access']
        new_refresh = serializer.validated_data.get('refresh', refresh_token)

        access_lifetime = settings.SIMPLE_JWT['ACCESS_TOKEN_LIFETIME']
        refresh_lifetime = settings.SIMPLE_JWT['REFRESH_TOKEN_LIFETIME']
        response.set_cookie(_ACCESS_COOKIE, access, **_cookie_kwargs(int(access_lifetime.total_seconds())))
        response.set_cookie(_REFRESH_COOKIE, new_refresh, **_cookie_kwargs(int(refresh_lifetime.total_seconds())))
        return response
