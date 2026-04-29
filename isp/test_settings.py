import os

# Must be set before importing base settings to bypass prod guards
os.environ['DJANGO_DEBUG'] = 'True'
os.environ.setdefault('DJANGO_SECRET_KEY', 'test-secret-key-not-for-production')

from isp.settings import *  # noqa: E402, F401, F403, F405

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': ':memory:',
    }
}

# Disable throttling so tests are not rate-limited
REST_FRAMEWORK = {
    **REST_FRAMEWORK,  # noqa: F405
    'DEFAULT_THROTTLE_CLASSES': [],
    'DEFAULT_THROTTLE_RATES': {},
}

# Faster password hashing in tests
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
