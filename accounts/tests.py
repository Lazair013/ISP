from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken


class RegisterViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()

    def test_register_creates_user(self):
        response = self.client.post(
            '/api/accounts/register/',
            {'username': 'newuser', 'password': 'Str0ng!pass'},
            format='json',
        )
        self.assertEqual(response.status_code, 201)
        self.assertTrue(User.objects.filter(username='newuser').exists())

    def test_register_stores_hashed_password(self):
        self.client.post(
            '/api/accounts/register/',
            {'username': 'hashtest', 'password': 'Str0ng!pass'},
            format='json',
        )
        user = User.objects.get(username='hashtest')
        self.assertFalse(user.check_password('wrong'))
        self.assertTrue(user.check_password('Str0ng!pass'))

    def test_register_rejects_duplicate_username(self):
        User.objects.create_user(username='existing', password='Str0ng!pass')
        response = self.client.post(
            '/api/accounts/register/',
            {'username': 'existing', 'password': 'Str0ng!pass'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_register_rejects_short_password(self):
        response = self.client.post(
            '/api/accounts/register/',
            {'username': 'shortpw', 'password': '123'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_register_rejects_common_password(self):
        response = self.client.post(
            '/api/accounts/register/',
            {'username': 'commonpw', 'password': 'password'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)


class LoginViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='loginuser', password='Str0ng!pass')

    def test_login_sets_cookies(self):
        response = self.client.post(
            '/api/accounts/login/',
            {'username': 'loginuser', 'password': 'Str0ng!pass'},
            format='json',
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn('access_token', response.cookies)
        self.assertIn('refresh_token', response.cookies)

    def test_login_cookies_are_httponly(self):
        response = self.client.post(
            '/api/accounts/login/',
            {'username': 'loginuser', 'password': 'Str0ng!pass'},
            format='json',
        )
        self.assertTrue(response.cookies['access_token']['httponly'])
        self.assertTrue(response.cookies['refresh_token']['httponly'])

    def test_login_rejects_invalid_credentials(self):
        response = self.client.post(
            '/api/accounts/login/',
            {'username': 'loginuser', 'password': 'wrongpassword'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)

    def test_login_rejects_nonexistent_user(self):
        response = self.client.post(
            '/api/accounts/login/',
            {'username': 'nobody', 'password': 'anything'},
            format='json',
        )
        self.assertEqual(response.status_code, 400)


class LogoutViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='logoutuser', password='Str0ng!pass')

    def test_logout_requires_authentication(self):
        response = self.client.post('/api/accounts/logout/')
        self.assertEqual(response.status_code, 401)

    def test_logout_clears_cookies(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post('/api/accounts/logout/')
        self.assertEqual(response.status_code, 200)
        # delete_cookie sets the cookie with max-age=0 to expire it in the browser
        self.assertIn('access_token', response.cookies)
        self.assertEqual(response.cookies['access_token']['max-age'], 0)


class TokenRefreshCookieViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='refreshuser', password='Str0ng!pass')

    def test_refresh_without_cookie_returns_401(self):
        response = self.client.post('/api/accounts/token/refresh/')
        self.assertEqual(response.status_code, 401)

    def test_refresh_with_invalid_token_returns_401(self):
        self.client.cookies['refresh_token'] = 'invalid.token.value'
        response = self.client.post('/api/accounts/token/refresh/')
        self.assertEqual(response.status_code, 401)


class DashboardViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='dashboarduser', password='Str0ng!pass')

    def test_dashboard_redirects_without_jwt_cookie(self):
        response = self.client.get('/dashboard/')
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, '/')

    def test_dashboard_allows_valid_jwt_cookie(self):
        refresh = RefreshToken.for_user(self.user)
        self.client.cookies['access_token'] = str(refresh.access_token)

        response = self.client.get('/dashboard/')

        self.assertEqual(response.status_code, 200)
