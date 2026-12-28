import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent


load_dotenv(BASE_DIR.parent / ".env")
load_dotenv(BASE_DIR / ".env")
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.getenv("DEBUG", "0") == "1"
ALLOWED_HOSTS = os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "catalog",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.getenv("POSTGRES_DB", "ticket"),
        "USER": os.getenv("POSTGRES_USER", "ticket"),
        "PASSWORD": os.getenv("POSTGRES_PASSWORD", ""),
        "HOST": os.getenv("DB_HOST", "db"),
        "PORT": os.getenv("DB_PORT", "5432"),
    }
}
LANGUAGE_CODE = "uz"
TIME_ZONE = "Asia/Tashkent"
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 50,
}


INSTALLED_APPS += ["accounts", "rest_framework_simplejwt.token_blacklist"]
REST_FRAMEWORK["DEFAULT_AUTHENTICATION_CLASSES"] = [
    "rest_framework_simplejwt.authentication.JWTAuthentication",
    "rest_framework.authentication.SessionAuthentication",
]
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"] = {"otp": "20/hour"}
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=10),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=1),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": True,
}
INSTALLED_APPS += ["booking"]
if os.getenv("DB_ENGINE", "postgres") == "sqlite":
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
            "OPTIONS": {"timeout": 15, "transaction_mode": "IMMEDIATE"},
        }
    }
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = ["rest_framework.renderers.JSONRenderer"]
REST_FRAMEWORK["EXCEPTION_HANDLER"] = "config.exceptions.api_error"
REST_FRAMEWORK["NUM_PROXIES"] = 0
OTP_DEMO = DEBUG and os.getenv("OTP_DEMO") == "1"
PAYMENT_MODE = os.getenv("PAYMENT_MODE", "disabled")
PUBLIC_ORIGIN = os.getenv("PUBLIC_ORIGIN", "http://127.0.0.1:8081").rstrip("/")
TWILIO_ACCOUNT_SID = os.getenv("TWILIO_ACCOUNT_SID", "")
TWILIO_AUTH_TOKEN = os.getenv("TWILIO_AUTH_TOKEN", "")
TWILIO_MESSAGING_SERVICE_SID = os.getenv("TWILIO_MESSAGING_SERVICE_SID", "")
PAYME_MERCHANT_ID = os.getenv("PAYME_MERCHANT_ID", "")
PAYME_LOGIN = os.getenv("PAYME_LOGIN", "Paycom")
PAYME_KEY = os.getenv("PAYME_KEY", "")
CLICK_MERCHANT_ID = os.getenv("CLICK_MERCHANT_ID", "")
CLICK_SERVICE_ID = os.getenv("CLICK_SERVICE_ID", "")
CLICK_SECRET = os.getenv("CLICK_SECRET", "")
FRONTEND = BASE_DIR.parent / "frontend"
if PAYMENT_MODE not in ("disabled", "demo", "sandbox", "live") or (
    PAYMENT_MODE == "demo" and not DEBUG
):
    raise RuntimeError("Demo payments require DEBUG=1")
if PAYMENT_MODE == "live" and (
    os.getenv("PRODUCTION") != "1" or not PUBLIC_ORIGIN.startswith("https://")
):
    raise RuntimeError("Live payments require production and HTTPS")


INSTALLED_APPS += ["payments"]

INSTALLED_APPS += ["tickets"]

# Production mode requires a real TLS reverse proxy and explicit hosts.
PRODUCTION = os.getenv("PRODUCTION", "0") == "1"
if PRODUCTION:
    if (
        not os.getenv("REDIS_URL")
        or not os.getenv("POSTGRES_PASSWORD")
        or DATABASES["default"]["ENGINE"].endswith("sqlite")
        or os.getenv("OTP_DEMO") == "1"
        or os.getenv("SEED_DEMO") == "1"
        or PAYMENT_MODE in ("demo", "sandbox")
        or SECRET_KEY == "GENERATE_SECRET"
        or os.getenv("POSTGRES_PASSWORD") == "GENERATE_DB"
    ):
        raise RuntimeError(
            "Production requires private secrets, PostgreSQL, Redis and no demo flags"
        )
    if (
        DEBUG
        or len(SECRET_KEY) < 50
        or SECRET_KEY.startswith("replace-")
        or os.getenv("POSTGRES_PASSWORD", "").startswith("replace-")
    ):
        raise RuntimeError("Unsafe production configuration")
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
    CSRF_TRUSTED_ORIGINS = [
        x for x in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",") if x
    ]
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
REST_FRAMEWORK["DEFAULT_THROTTLE_CLASSES"] = [
    "rest_framework.throttling.AnonRateThrottle",
    "rest_framework.throttling.UserRateThrottle",
]
REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"].update({"anon": "120/min", "user": "240/min"})
if os.getenv("REDIS_URL"):
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": os.getenv("REDIS_URL", "redis://redis:6379/0"),
        }
    }
MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation." + n}
    for n in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
CSRF_COOKIE_SAMESITE = "Lax"
MIDDLEWARE.insert(0, "config.exceptions.PrivateResponse")
