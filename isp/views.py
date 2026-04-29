from django.shortcuts import redirect
from django.views.generic import TemplateView
from rest_framework.exceptions import AuthenticationFailed

from accounts.authentication import CookieJWTAuthentication


class DashboardView(TemplateView):
    template_name = 'dashboard.html'

    def dispatch(self, request, *args, **kwargs):
        try:
            auth_result = CookieJWTAuthentication().authenticate(request)
        except AuthenticationFailed:
            auth_result = None

        if auth_result is None:
            return redirect('/')

        request.user, request.auth = auth_result
        return super().dispatch(request, *args, **kwargs)
