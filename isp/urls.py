from django.contrib import admin
from django.urls import include, path
from django.views.generic import TemplateView
from drf_spectacular.views import SpectacularAPIView, SpectacularRedocView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from isp.health import health
from isp.views import DashboardView

urlpatterns = [
    path('', TemplateView.as_view(template_name='login.html')),
    path('dashboard/', DashboardView.as_view(), name='dashboard'),
    path('health/', health, name='health'),

    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path('api/docs/', SpectacularSwaggerView.as_view(url_name='schema'), name='swagger-ui'),
    path('api/redoc/', SpectacularRedocView.as_view(url_name='schema'), name='redoc'),

    path('api/token/', TokenObtainPairView.as_view(), name='token_obtain_pair'),
    path('api/token/refresh/', TokenRefreshView.as_view(), name='token_refresh'),

    path('api/accounts/', include('accounts.urls')),
    path('admin/', admin.site.urls),

    path('api/nasa/', include('nasa.urls')),
    path('api/weather/', include('weather.urls')),
]
