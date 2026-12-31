import os
from pathlib import Path

import dj_database_url
from django.core.exceptions import ImproperlyConfigured
from dotenv import load_dotenv

# Build paths inside the project like this: BASE_DIR / 'subdir'.
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DJANGO_ENV = os.getenv("DJANGO_ENV", "production").strip().lower()
if DJANGO_ENV not in {"development", "test", "production"}:
    raise ImproperlyConfigured("DJANGO_ENV must be development, test, or production.")
PRODUCTION = DJANGO_ENV == "production"
_debug = os.getenv("DEBUG", "false" if PRODUCTION else "true").strip().lower()
if _debug not in {"true", "false"} or (PRODUCTION and _debug == "true"):
    raise ImproperlyConfigured("DEBUG must be false in production; use true or false.")
DEBUG = _debug == "true"
SECRET_KEY = os.getenv("SECRET_KEY") or ("" if PRODUCTION else "dev-only-secret-key")
if PRODUCTION and (
    len(SECRET_KEY) < 50 or len(set(SECRET_KEY)) < 5
    or SECRET_KEY.lower().startswith(("django-insecure-", "change-me", "changeme", "dev-only", "replace-me"))
):
    raise ImproperlyConfigured("Set a strong, unique SECRET_KEY before starting production.")
ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "" if PRODUCTION else "127.0.0.1,localhost,testserver").split(",")
    if host.strip()
]
if PRODUCTION:
    if not ALLOWED_HOSTS or "*" in ALLOWED_HOSTS:
        raise ImproperlyConfigured("Set explicit ALLOWED_HOSTS before starting production.")
    # The container probes an unproxied, local-only health URL.
    if "127.0.0.1" not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append("127.0.0.1")
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(",")
    if origin.strip()
]
NANDE_OWNER_USERNAME = os.getenv("NANDE_OWNER_USERNAME", "")
NANDE_SUMMARY_TOKEN = os.getenv("NANDE_SUMMARY_TOKEN", "")
AUTHENTICATION_BACKENDS = ["accounts.backends.OwnerBackend"]

DEV_DASHBOARD_URL = os.getenv("DEV_DASHBOARD_URL", "http://127.0.0.1:8101")
KNOWLEDGE_SYSTEM_URL = os.getenv("KNOWLEDGE_SYSTEM_URL", "http://127.0.0.1:8102")
KNOWLEDGE_BASE_URL = os.getenv("KNOWLEDGE_BASE_URL", "http://127.0.0.1:8103")
TASK_MANAGER_URL = os.getenv("TASK_MANAGER_URL", "http://127.0.0.1:8104")
ECOSYSTEM_CURRENT_SERVICE = os.getenv("ECOSYSTEM_CURRENT_SERVICE", "dev_dashboard")
ECOSYSTEM_HEALTH_TIMEOUT = float(os.getenv("ECOSYSTEM_HEALTH_TIMEOUT", "0.8"))
ECOSYSTEM_URLS = {
    "dev_dashboard": DEV_DASHBOARD_URL,
    "knowledge_system": KNOWLEDGE_SYSTEM_URL,
    "knowledge_base": KNOWLEDGE_BASE_URL,
    "team_task_manager": TASK_MANAGER_URL,
}
ECOSYSTEM_APPS = [
    {"id": "dev_dashboard", "label": "Home", "url": DEV_DASHBOARD_URL},
    {"id": "knowledge_system", "label": "Knowledge", "url": KNOWLEDGE_SYSTEM_URL},
    {"id": "knowledge_base", "label": "Base", "url": KNOWLEDGE_BASE_URL},
    {"id": "team_task_manager", "label": "Tasks", "url": TASK_MANAGER_URL},
]
ECOSYSTEM_HEALTH_URLS = {
    "dev_dashboard": os.getenv("DEV_DASHBOARD_HEALTH_URL", f"{DEV_DASHBOARD_URL.rstrip('/')}/healthz/"),
    "knowledge_system": os.getenv("KNOWLEDGE_SYSTEM_HEALTH_URL", f"{KNOWLEDGE_SYSTEM_URL.rstrip('/')}/healthz/"),
    "knowledge_base": os.getenv("KNOWLEDGE_BASE_HEALTH_URL", f"{KNOWLEDGE_BASE_URL.rstrip('/')}/healthz/"),
    "team_task_manager": os.getenv("TASK_MANAGER_HEALTH_URL", f"{TASK_MANAGER_URL.rstrip('/')}/healthz/"),
}
ECOSYSTEM_READINESS_URLS = {
    "team_task_manager": os.getenv("TASK_MANAGER_READINESS_URL", f"{TASK_MANAGER_URL.rstrip('/')}/readyz/"),
}
ECOSYSTEM_SUMMARY_URLS = {
    "dev_dashboard": os.getenv("DEV_DASHBOARD_SUMMARY_URL", ""),
    "knowledge_system": os.getenv("KNOWLEDGE_SYSTEM_SUMMARY_URL", ""),
    "knowledge_base": os.getenv("KNOWLEDGE_BASE_SUMMARY_URL", f"{KNOWLEDGE_BASE_URL.rstrip('/')}/ecosystem/summary/"),
    "team_task_manager": os.getenv("TASK_MANAGER_SUMMARY_URL", f"{TASK_MANAGER_URL.rstrip('/')}/ecosystem/summary/"),
}
ECOSYSTEM_SUMMARY_TOKENS = {
    "dev_dashboard": os.getenv("DEV_DASHBOARD_SUMMARY_TOKEN", ""),
    "knowledge_system": os.getenv("KNOWLEDGE_SYSTEM_SUMMARY_TOKEN", ""),
}


# Application definition

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "accounts",
    "goals",
    "habits",
    "reviews",
    "dashboard",
    "projects_overview",
    "api",
    "core",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "core.nande_i18n.NandeLocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

if not DEBUG:
    MIDDLEWARE.insert(1, "whitenoise.middleware.WhiteNoiseMiddleware")

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.ecosystem",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"


database_url = os.getenv("DATABASE_URL")
if database_url:
    DATABASES = {
        "default": dj_database_url.parse(database_url, conn_max_age=600)
    }
else:
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "db.sqlite3",
        }
    }


# Password validation
AUTH_PASSWORD_VALIDATORS = [
    {
        "NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.MinimumLengthValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.CommonPasswordValidator",
    },
    {
        "NAME": "django.contrib.auth.password_validation.NumericPasswordValidator",
    },
]


# Internationalization
LANGUAGE_CODE = "en-us"
LANGUAGES = [("en", "English"), ("ru", "Русский")]
LOCALE_PATHS = [BASE_DIR / "locale"]
TIME_ZONE = os.getenv("TIME_ZONE", "Asia/Yekaterinburg")

USE_I18N = True
USE_TZ = True


STATIC_URL = "/static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": (
            "django.contrib.staticfiles.storage.StaticFilesStorage"
            if DEBUG
            else "whitenoise.storage.CompressedManifestStaticFilesStorage"
        ),
    },
}

SECURE_PROXY_SSL_HEADER = (
    ("HTTP_X_FORWARDED_PROTO", "https")
    if os.getenv("SECURE_PROXY_SSL_HEADER", "False").lower() == "true"
    else None
)
SECURE_SSL_REDIRECT = os.getenv("SECURE_SSL_REDIRECT", "False").lower() == "true"
SECURE_REDIRECT_EXEMPT = [r"^healthz/$"]
SESSION_COOKIE_SECURE = os.getenv("SESSION_COOKIE_SECURE", str(not DEBUG)).lower() == "true"
CSRF_COOKIE_SECURE = os.getenv("CSRF_COOKIE_SECURE", str(not DEBUG)).lower() == "true"
LANGUAGE_COOKIE_SECURE = SESSION_COOKIE_SECURE
LANGUAGE_COOKIE_HTTPONLY = True
LANGUAGE_COOKIE_SAMESITE = "Lax"
SECURE_HSTS_SECONDS = int(os.getenv("SECURE_HSTS_SECONDS", "0"))
SECURE_HSTS_INCLUDE_SUBDOMAINS = (
    os.getenv("SECURE_HSTS_INCLUDE_SUBDOMAINS", "False").lower() == "true"
)
SECURE_HSTS_PRELOAD = os.getenv("SECURE_HSTS_PRELOAD", "False").lower() == "true"

LOGIN_URL = "/accounts/login/"
LOGIN_REDIRECT_URL = "accounts:profile"
LOGOUT_REDIRECT_URL = "dashboard:home"

# Default primary key field type
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
