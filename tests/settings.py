"""The Django of the tests: a site with sign in and the guards."""

from pathlib import Path

from fakeredis import FakeConnection

SECRET_KEY = "tests"  # noqa: S105
ROOT_URLCONF = "tests.urls"
INSTALLED_APPS = [
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.admin",
    "django.contrib.messages",
    "django_slow_bot_visitors",  # before django_waf: its page of the challenge
    "django_waf",
]
MIDDLEWARE = [
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_slow_bot_visitors.waf_middleware.WafMiddleware",  # after: who signed in passes
    "django.contrib.messages.middleware.MessageMiddleware",
    "django_slow_bot_visitors.crawler_guard.CrawlerGuard",
    "django_slow_bot_visitors.visitor_guard.VisitorGuard",
]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}}
# Redis, as django-waf needs it; fakeredis in the tests: no server, no network
CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": "redis://localhost:6379/0",
        "OPTIONS": {"CONNECTION_POOL_KWARGS": {"connection_class": FakeConnection}},
    }
}
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.i18n",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
USE_I18N = True
# the nginx of the container: the address of the visitor is that which it adds to X-Forwarded-For
DJANGO_WAF_TRUSTED_PROXIES = ["127.0.0.0/8"]
DJANGO_WAF_FEED_ENABLED = False
DJANGO_WAF_SIGNING_KEY = "tests"
DJANGO_WAF_BLOCK_RESPONSE_HANDLER = "django_slow_bot_visitors.waf_handlers.blocked"
DJANGO_WAF_THROTTLE_RESPONSE_HANDLER = "django_slow_bot_visitors.waf_handlers.throttled"
LOGGING = {
    "version": 1,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "loggers": {"django_waf": {"handlers": ["console"], "level": "WARNING"}},
}
LANGUAGES = [("en", "English"), ("de", "German"), ("es", "Spanish")]
ROBOTS_FILE = Path(__file__).parent / "robots.txt"
SLOW_BOT_VISITORS = {
    "EXEMPT_PATHS": [r"^/static/", r"^/accounts/"],
    "RULES": [
        {"name": "pages-minute", "rate": "3/m"},
        {"name": "downloads", "rate": "1/h", "paths": [r"\.csv$"]},
        {"name": "columns", "rate": "2/5s", "key": "shared", "params": ["col"]},
    ],
    "ROBOTS": "tests.urls.robots_text",
}

STATIC_URL = "/static/"
