"""Safe local defaults; explicit environment configuration for any deployment."""

import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ORTIDA_MODE = os.environ.get("ORTIDA_MODE", "synthetic")
if ORTIDA_MODE != "synthetic":
    raise ImproperlyConfigured("Only the synthetic canonical dataset is implemented.")
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY") or ("local-synthetic-development-key-only" if DEBUG else "")
if not SECRET_KEY or (not DEBUG and len(SECRET_KEY) < 50):
    raise ImproperlyConfigured("Set a unique DJANGO_SECRET_KEY of at least 50 characters outside debug.")
ALLOWED_HOSTS = [h.strip() for h in os.environ.get("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",") if h.strip()]
ON_RAILWAY = bool(os.environ.get("RAILWAY_ENVIRONMENT_ID"))
CREATOR_PREVIEW = os.environ.get("ORTIDA_CREATOR_PREVIEW") == "1"
if CREATOR_PREVIEW and (not DEBUG or ON_RAILWAY):
    raise ImproperlyConfigured("The creator preview is available only in local development.")
HOSTED_CREATOR_PREVIEW = os.environ.get("ORTIDA_HOSTED_CREATOR_PREVIEW") == "1"
CREATOR_PREVIEW_PASSWORD = os.environ.get("ORTIDA_CREATOR_PREVIEW_PASSWORD", "")
if HOSTED_CREATOR_PREVIEW and (
    not ON_RAILWAY or DEBUG or len(CREATOR_PREVIEW_PASSWORD) < 32
    or not CREATOR_PREVIEW_PASSWORD.isascii() or not CREATOR_PREVIEW_PASSWORD.isprintable()
):
    raise ImproperlyConfigured("The hosted preview requires Railway, debug off and a strong ASCII preview password.")
if ON_RAILWAY:
    ALLOWED_HOSTS.append("healthcheck.railway.app")
CSRF_TRUSTED_ORIGINS = [o for o in os.environ.get("DJANGO_CSRF_TRUSTED_ORIGINS", "").split(",") if o]
INSTALLED_APPS = [
    "django.contrib.auth", "django.contrib.contenttypes", "django.contrib.sessions",
    "django.contrib.messages", "django.contrib.staticfiles", "rest_framework",
    "drf_spectacular", "django_otp", "django_otp.plugins.otp_totp", "ortida.core",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware", "whitenoise.middleware.WhiteNoiseMiddleware",
    "ortida.core.middleware.HostedPreviewMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware", "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware", "django_otp.middleware.OTPMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware", "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "ortida.core.middleware.SecurityHeadersMiddleware",
]
ROOT_URLCONF = "ortida.urls"
WSGI_APPLICATION = "ortida.wsgi.application"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"], "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages", "ortida.core.i18n.context",
    ]},
}]
DATABASES = {"default": dj_database_url.config(default=f"sqlite:///{(BASE_DIR / 'local.sqlite3').as_posix()}", conn_max_age=0)}
if CREATOR_PREVIEW and DATABASES["default"].get("HOST") not in {None, "", "localhost", "127.0.0.1", "::1"}:
    raise ImproperlyConfigured("The creator preview requires a local database.")
if DATABASES["default"]["ENGINE"].endswith("postgresql"):
    DATABASES["default"]["CONN_HEALTH_CHECKS"] = True
elif not DEBUG:
    raise ImproperlyConfigured("Set DATABASE_URL to a PostgreSQL database outside debug.")
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 12}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "uz-latn"
LANGUAGES = [("uz", "O‘zbekcha"), ("ru", "Русский"), ("en", "English")]
TIME_ZONE = "Asia/Tashkent"
USE_I18N = True
LOCALE_PATHS = [BASE_DIR / "locale"]
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STATICFILES_DIRS = [BASE_DIR / "static"]
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage", "OPTIONS": {
        "location": BASE_DIR / "media" / "private", "file_permissions_mode": 0o600, "directory_permissions_mode": 0o700,
    }},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
REST_FRAMEWORK = {
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_AUTHENTICATION_CLASSES": ["rest_framework.authentication.SessionAuthentication"],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    "DEFAULT_THROTTLE_CLASSES": ["rest_framework.throttling.AnonRateThrottle"],
    "DEFAULT_THROTTLE_RATES": {"anon": "60/min"},
}
SPECTACULAR_SETTINGS = {"TITLE": "Ortida synthetic read API", "VERSION": "1.0.0", "SERVE_INCLUDE_SCHEMA": False}
CELERY_BROKER_URL = os.environ.get("CELERY_BROKER_URL", "redis://127.0.0.1:56379/0")
CELERY_TASK_SERIALIZER = "json"
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_RESULT_SERIALIZER = "json"
CELERY_TASK_IGNORE_RESULT = True
CELERY_TASK_TIME_LIMIT = 120
CELERY_TASK_SOFT_TIME_LIMIT = 90
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_SSL_REDIRECT = not DEBUG
SECURE_HSTS_SECONDS = 31536000 if not DEBUG else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = "DENY"
# Only enable proxy trust at the known Railway ingress, never on an arbitrary untrusted proxy.
if ON_RAILWAY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_REDIRECT_EXEMPT = [r"^healthz$"]
DATA_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 1024 * 1024
