"""
Django settings for core project.
"""

from pathlib import Path
import os
import dj_database_url

BASE_DIR = Path(__file__).resolve().parent.parent

# در سرور متغیر محیطی PRODUCTION=True را ست کن؛ در لوکال False یا تعریف‌نشده بماند
IS_PRODUCTION = os.environ.get('PRODUCTION', '').lower() in ('true', '1', 'yes')

SECRET_KEY = (
    os.environ.get('DJANGO_SECRET_KEY')
    or os.environ.get('SECRET_KEY')
    or 'django-insecure-zva==05-eht3ou%gsshe&-l#8w#e09o-l!+pfhdd%7-(419f_*'
)

DEBUG = not IS_PRODUCTION

if IS_PRODUCTION:
    ALLOWED_HOSTS = [
        'kidomarket.ir',
        'www.kidomarket.ir',
        '213.176.28.123',
    ]
    extra_hosts = os.environ.get('EXTRA_ALLOWED_HOSTS', '')
    if extra_hosts:
        ALLOWED_HOSTS.extend([h.strip() for h in extra_hosts.split(',') if h.strip()])

    CSRF_TRUSTED_ORIGINS = [
        'https://kidomarket.ir',
        'https://www.kidomarket.ir',
    ]
    extra_origins = os.environ.get('EXTRA_CSRF_TRUSTED_ORIGINS', '')
    if extra_origins:
        CSRF_TRUSTED_ORIGINS.extend([o.strip() for o in extra_origins.split(',') if o.strip()])

    # تنظیمات امنیتی HTTPS و کوکی‌ها برای پروداکشن
    SECURE_SSL_REDIRECT = True
    SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = int(os.environ.get('SECURE_HSTS_SECONDS', '3600'))
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True
else:
    ALLOWED_HOSTS = ['127.0.0.1', 'localhost']


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'products',
    'cart',
    'orders',
    'payment',
    'accounts',
    'dashboard',
    'coupens',
    'cloudinary_storage',
    'cloudinary',
    'support',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'whitenoise.middleware.WhiteNoiseMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'core.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'cart.context_processors.cart',
                'products.context_processors.categories_context',
            ],
        },
    },
]

WSGI_APPLICATION = 'core.wsgi.application'


# Database
DATABASES = {
    'default': dj_database_url.config(
        default='sqlite:///' + str(BASE_DIR / 'db.sqlite3'),
        conn_max_age=600
    )
}


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


# Internationalization
LANGUAGE_CODE = 'fa'

TIME_ZONE = 'Asia/Tehran'

USE_I18N = True

USE_TZ = True


# Static & Media files
STATIC_URL = '/static/'
STATICFILES_DIRS = [
    BASE_DIR / 'static',
]
STATIC_ROOT = BASE_DIR / 'staticfiles'

MEDIA_URL = '/media/'
MEDIA_ROOT = os.path.join(BASE_DIR, 'media')

USE_CLOUDINARY = bool(os.environ.get('CLOUDINARY_URL'))

if IS_PRODUCTION and USE_CLOUDINARY:
    CLOUDINARY_STORAGE = {
        'CLOUDINARY_URL': os.environ.get('CLOUDINARY_URL')
    }
    STORAGES = {
        "default": {
            "BACKEND": "cloudinary_storage.storage.MediaCloudinaryStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
elif IS_PRODUCTION:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage",
        },
    }
else:
    STORAGES = {
        "default": {
            "BACKEND": "django.core.files.storage.FileSystemStorage",
        },
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# نمایش خطاهای ۵۰۰ در لاگ سرور
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
    },
}

TELEGRAM_BOT_TOKEN = os.environ.get('TELEGRAM_BOT_TOKEN', '9158960299:AAHJHgTrc_vkt6PqhS4dN1P3NkWINICb23M')
TELEGRAM_ADMIN_CHAT_ID = os.environ.get('TELEGRAM_ADMIN_CHAT_ID', '1471221853')
TELEGRAM_CHANNEL_ID = os.environ.get('TELEGRAM_CHANNEL_ID', '@KidoMarkett')
SITE_URL = os.environ.get('SITE_URL', 'https://kidomarket.ir')

# settings.py
ZIBAL_MERCHANT = "6b158067190bbcb56f2e03ad"


# نمایش خطاهای ۵۰۰ در لاگ سرور و لاگ‌های حساب کاربری / پیامک
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {
        'console': {
            'class': 'logging.StreamHandler',
        },
    },
    'loggers': {
        'django.request': {
            'handlers': ['console'],
            'level': 'ERROR',
            'propagate': False,
        },
        'accounts': {
            'handlers': ['console'],
            'level': 'INFO',
            'propagate': False,
        },
    },
}

IRANPAYAMAK_API_KEY = os.environ.get(
    "IRANPAYAMAK_API_KEY",
    "0cK0k9SEIvqTfm7y0usAkrjLH67JhtcoUoqgSI5jdZfyhSXj8T",
)
IRANPAYAMAK_PATTERN_CODE = os.environ.get("IRANPAYAMAK_PATTERN_CODE", "rCj9uAErDB")
IRANPAYAMAK_LINE_NUMBER = os.environ.get("IRANPAYAMAK_LINE_NUMBER", "0911490985")
IRANPAYAMAK_OTP_ATTR = os.environ.get("IRANPAYAMAK_OTP_ATTR", "code")

IRANPAYAMAK_PROXY_URL = os.environ.get("IRANPAYAMAK_PROXY_URL", "").strip()
IRANPAYAMAK_PROXIES = (
    {"http": IRANPAYAMAK_PROXY_URL, "https": IRANPAYAMAK_PROXY_URL}
    if IRANPAYAMAK_PROXY_URL
    else None
)