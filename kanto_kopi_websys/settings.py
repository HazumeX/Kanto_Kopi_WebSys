"""
Django settings for the Kanto Kopi Web System.

Values that differ between machines (secret key, debug flag, allowed hosts)
can be overridden with environment variables so the same settings file works
for local development and deployment.
"""
import os
from pathlib import Path

from django.contrib.messages import constants as message_constants

BASE_DIR = Path(__file__).resolve().parent.parent


def env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in {'1', 'true', 'yes', 'on'}


# --- Security ---------------------------------------------------------------
SECRET_KEY = os.environ.get(
    'KANTO_SECRET_KEY',
    'django-insecure-kanto-kopi-websys-dev-only-change-me-in-production',
)
DEBUG = env_bool('KANTO_DEBUG', True)
ALLOWED_HOSTS = [h for h in os.environ.get('KANTO_ALLOWED_HOSTS', '127.0.0.1,localhost').split(',') if h]
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get('KANTO_CSRF_TRUSTED_ORIGINS', '').split(',') if o]


# --- Applications -----------------------------------------------------------
INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'django.contrib.humanize',
    'core.apps.CoreConfig',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'kanto_kopi_websys.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'core.context_processors.kanto',
            ],
        },
    },
]

WSGI_APPLICATION = 'kanto_kopi_websys.wsgi.application'


# --- Database ---------------------------------------------------------------
DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# --- Auth -------------------------------------------------------------------
AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator', 'OPTIONS': {'min_length': 6}},
]

LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'dashboard'
LOGOUT_REDIRECT_URL = 'login'


# --- Localisation (Philippines) ---------------------------------------------
LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Asia/Manila'
USE_I18N = True
USE_TZ = True


# --- Static & media ---------------------------------------------------------
STATIC_URL = 'static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = BASE_DIR / 'media'

FILE_UPLOAD_MAX_MEMORY_SIZE = 5 * 1024 * 1024  # 5 MB


# --- Messages: map Django levels onto the CSS classes used by the UI --------
MESSAGE_TAGS = {
    message_constants.DEBUG: 'info',
    message_constants.INFO: 'info',
    message_constants.SUCCESS: 'success',
    message_constants.WARNING: 'warning',
    message_constants.ERROR: 'error',
}


# --- Sessions ---------------------------------------------------------------
SESSION_COOKIE_AGE = 60 * 60 * 12  # 12 hours – one shop day


# --- App specific -----------------------------------------------------------
KANTO = {
    'SHOP_NAME': 'Kanto Coffee',
    'CURRENCY': '₱',
    'ORDER_POLL_SECONDS': 10,
}
