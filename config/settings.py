import os
import secrets
import warnings
from pathlib import Path
from urllib.parse import urlsplit

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

debug_value = os.environ.get("DJANGO_DEBUG", "False").strip().lower()
if debug_value not in {"1", "true", "yes", "0", "false", "no"}:
    raise ImproperlyConfigured("DJANGO_DEBUG must be set to a boolean value.")
DEBUG = debug_value in {"1", "true", "yes"}
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY")
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_SECRET_KEY must be configured when DJANGO_DEBUG is disabled."
        )
    SECRET_KEY = secrets.token_urlsafe(50)
    warnings.warn(
        "DJANGO_SECRET_KEY is unset; using an ephemeral development key.",
        RuntimeWarning,
    )
elif not DEBUG and (
    len(SECRET_KEY) < 50 or SECRET_KEY.startswith("django-insecure-")
):
    raise ImproperlyConfigured(
        "Production DJANGO_SECRET_KEY must be at least 50 characters and must not "
        "use Django's insecure development prefix."
    )

configured_hosts = os.environ.get("DJANGO_ALLOWED_HOSTS", "")
ALLOWED_HOSTS = [
    host.strip()
    for host in configured_hosts.split(",")
    if host.strip()
]
if not ALLOWED_HOSTS:
    if not DEBUG:
        raise ImproperlyConfigured(
            "DJANGO_ALLOWED_HOSTS must be configured when DJANGO_DEBUG is disabled."
        )
    ALLOWED_HOSTS = ["localhost", ".localhost", "127.0.0.1", "testserver"]
if any(
    host == "*"
    or any(character in host for character in "/\\?#@")
    or any(character.isspace() for character in host)
    for host in ALLOWED_HOSTS
):
    raise ImproperlyConfigured(
        "DJANGO_ALLOWED_HOSTS must contain hostnames only; wildcards are not allowed."
    )

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'rest_framework',
    'rest_framework.authtoken',
    'users',
    'vendors',
    'orders',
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

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.debug',
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

if DEBUG:
    try:
        SQLITE_TIMEOUT = float(os.environ.get("SQLITE_TIMEOUT", "20"))
    except ValueError as error:
        raise ImproperlyConfigured("SQLITE_TIMEOUT must be a number.") from error
    if SQLITE_TIMEOUT <= 0:
        raise ImproperlyConfigured("SQLITE_TIMEOUT must be positive.")
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
            'OPTIONS': {'timeout': SQLITE_TIMEOUT},
        }
    }
else:
    database_environment = {
        "DB_NAME": os.environ.get("DB_NAME", "").strip(),
        "DB_USER": os.environ.get("DB_USER", "").strip(),
        "DB_PASSWORD": os.environ.get("DB_PASSWORD", ""),
        "DB_HOST": os.environ.get("DB_HOST", "").strip(),
        "DB_PORT": os.environ.get("DB_PORT", "").strip(),
    }
    missing_database_settings = [
        name for name, value in database_environment.items() if not value
    ]
    if missing_database_settings:
        raise ImproperlyConfigured(
            "The following database environment variables are required when "
            "DJANGO_DEBUG is disabled: "
            + ", ".join(missing_database_settings)
        )
    try:
        database_port = int(database_environment["DB_PORT"])
    except ValueError as error:
        raise ImproperlyConfigured("DB_PORT must be an integer.") from error
    if database_port < 1:
        raise ImproperlyConfigured("DB_PORT must be a positive integer.")

    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': database_environment["DB_NAME"],
            'USER': database_environment["DB_USER"],
            'PASSWORD': database_environment["DB_PASSWORD"],
            'HOST': database_environment["DB_HOST"],
            'PORT': database_port,
        }
    }

if DEBUG:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
        }
    }
else:
    redis_url = os.environ.get("REDIS_URL", "").strip()
    if not redis_url:
        raise ImproperlyConfigured(
            "REDIS_URL must be configured when DJANGO_DEBUG is disabled."
        )
    try:
        parsed_redis_url = urlsplit(redis_url)
        redis_hostname = parsed_redis_url.hostname
        redis_port = parsed_redis_url.port
    except ValueError:
        raise ImproperlyConfigured(
            "REDIS_URL must be a valid Redis connection URL."
        ) from None
    if (
        parsed_redis_url.scheme not in {"redis", "rediss"}
        or not redis_hostname
        or (redis_port is not None and not 1 <= redis_port <= 65535)
    ):
        raise ImproperlyConfigured(
            "REDIS_URL must be a valid Redis connection URL."
        )
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": redis_url,
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'en-us'
TIME_ZONE = 'Africa/Nairobi'
USE_I18N = True
USE_TZ = True

STATIC_URL = 'static/'
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'
AUTH_USER_MODEL = 'users.User'
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"

delivery_proof_storage_backend = os.environ.get(
    "DELIVERY_PROOF_STORAGE_BACKEND",
    "local" if DEBUG else "s3",
).strip().lower()
if delivery_proof_storage_backend == "s3":
    delivery_proof_storage_environment = {
        "DELIVERY_PROOF_BUCKET_NAME": os.environ.get(
            "DELIVERY_PROOF_BUCKET_NAME", ""
        ).strip(),
        "DELIVERY_PROOF_ENDPOINT_URL": os.environ.get(
            "DELIVERY_PROOF_ENDPOINT_URL", ""
        ).strip(),
        "DELIVERY_PROOF_REGION": os.environ.get(
            "DELIVERY_PROOF_REGION", ""
        ).strip(),
        "DELIVERY_PROOF_ACCESS_KEY_ID": os.environ.get(
            "DELIVERY_PROOF_ACCESS_KEY_ID", ""
        ).strip(),
        "DELIVERY_PROOF_SECRET_ACCESS_KEY": os.environ.get(
            "DELIVERY_PROOF_SECRET_ACCESS_KEY", ""
        ),
    }
    missing_delivery_proof_settings = [
        name
        for name, value in delivery_proof_storage_environment.items()
        if not value
    ]
    if missing_delivery_proof_settings:
        raise ImproperlyConfigured(
            "The following environment variables are required for S3 delivery "
            "proof storage: " + ", ".join(missing_delivery_proof_settings)
        )
    if not delivery_proof_storage_environment[
        "DELIVERY_PROOF_ENDPOINT_URL"
    ].startswith("https://"):
        raise ImproperlyConfigured(
            "DELIVERY_PROOF_ENDPOINT_URL must use HTTPS."
        )
    delivery_proof_storage = {
        "BACKEND": "storages.backends.s3.S3Storage",
        "OPTIONS": {
            "bucket_name": delivery_proof_storage_environment[
                "DELIVERY_PROOF_BUCKET_NAME"
            ],
            "endpoint_url": delivery_proof_storage_environment[
                "DELIVERY_PROOF_ENDPOINT_URL"
            ],
            "region_name": delivery_proof_storage_environment[
                "DELIVERY_PROOF_REGION"
            ],
            "access_key": delivery_proof_storage_environment[
                "DELIVERY_PROOF_ACCESS_KEY_ID"
            ],
            "secret_key": delivery_proof_storage_environment[
                "DELIVERY_PROOF_SECRET_ACCESS_KEY"
            ],
            "default_acl": None,
            "querystring_auth": True,
            "file_overwrite": False,
            "object_parameters": {"CacheControl": "private, no-store"},
        },
    }
elif delivery_proof_storage_backend == "local" and DEBUG:
    delivery_proof_storage = {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    }
else:
    raise ImproperlyConfigured(
        "DELIVERY_PROOF_STORAGE_BACKEND must be 's3' in production; "
        "'local' is available only when DJANGO_DEBUG is enabled."
    )

STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
    "delivery_proofs": delivery_proof_storage,
}

EMAIL_HOST = os.environ.get("EMAIL_HOST", "").strip()
SMTP_EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
EMAIL_BACKEND = os.environ.get(
    "EMAIL_BACKEND",
    SMTP_EMAIL_BACKEND
    if EMAIL_HOST
    else "django.core.mail.backends.console.EmailBackend",
).strip()
CONSOLE_EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
if not EMAIL_BACKEND:
    raise ImproperlyConfigured("EMAIL_BACKEND must not be empty.")
if not DEBUG and EMAIL_BACKEND == CONSOLE_EMAIL_BACKEND:
    raise ImproperlyConfigured(
        "A non-console email backend must be configured when DEBUG is disabled."
    )
if not DEBUG and EMAIL_BACKEND == SMTP_EMAIL_BACKEND and not EMAIL_HOST:
    raise ImproperlyConfigured(
        "EMAIL_HOST must be configured for SMTP email delivery when DEBUG is disabled."
    )
try:
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
except ValueError as error:
    raise ImproperlyConfigured("EMAIL_PORT must be an integer.") from error
if EMAIL_PORT < 1:
    raise ImproperlyConfigured("EMAIL_PORT must be a positive integer.")
try:
    EMAIL_TIMEOUT = int(os.environ.get("EMAIL_TIMEOUT", "10"))
except ValueError as error:
    raise ImproperlyConfigured("EMAIL_TIMEOUT must be an integer.") from error
if EMAIL_TIMEOUT < 1:
    raise ImproperlyConfigured("EMAIL_TIMEOUT must be a positive integer.")
EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "").strip()
EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")


def _email_boolean(name, default):
    value = os.environ.get(name, default).strip().lower()
    if value in {"1", "true", "yes"}:
        return True
    if value in {"0", "false", "no"}:
        return False
    raise ImproperlyConfigured(f"{name} must be set to a boolean value.")


EMAIL_USE_TLS = _email_boolean("EMAIL_USE_TLS", "true" if EMAIL_HOST else "false")
EMAIL_USE_SSL = _email_boolean("EMAIL_USE_SSL", "false")
if EMAIL_USE_TLS and EMAIL_USE_SSL:
    raise ImproperlyConfigured("EMAIL_USE_TLS and EMAIL_USE_SSL cannot both be enabled.")
DEFAULT_FROM_EMAIL = os.environ.get(
    "DEFAULT_FROM_EMAIL",
    "webmaster@localhost",
).strip()
if not DEBUG and EMAIL_BACKEND == SMTP_EMAIL_BACKEND:
    if not EMAIL_HOST_USER or not EMAIL_HOST_PASSWORD.strip():
        raise ImproperlyConfigured(
            "EMAIL_HOST_USER and EMAIL_HOST_PASSWORD must be configured for SMTP "
            "email delivery."
        )
    if not DEFAULT_FROM_EMAIL:
        raise ImproperlyConfigured(
            "DEFAULT_FROM_EMAIL must be configured for SMTP email delivery."
        )

REST_FRAMEWORK = {
    'DEFAULT_AUTHENTICATION_CLASSES': [
        'rest_framework.authentication.TokenAuthentication',
        'rest_framework.authentication.SessionAuthentication',
    ],
    'DEFAULT_PERMISSION_CLASSES': [
        'rest_framework.permissions.IsAuthenticated',
    ],
    'DEFAULT_THROTTLE_RATES': {
        'auth_login_ip': '30/minute',
        'auth_login_identity': '5/minute',
        'auth_otp_verify_ip': '60/minute',
        'auth_otp_verify_identity': '10/minute',
        'auth_otp_resend_ip': '10/minute',
        'auth_otp_resend_identity': '3/minute',
    },
}
