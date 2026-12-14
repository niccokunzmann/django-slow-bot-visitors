"""The settings of the tests of django-waf, with django-slow-bot-visitors as a site uses it.

Its middleware replaces that of django-waf, and its app comes before django_waf, so that its
page of the challenge replaces django-waf's.
"""

from tests.settings import *  # noqa: F403

MIDDLEWARE = [
    "django_slow_bot_visitors.waf_middleware.WafMiddleware"
    if name == "django_waf.middleware.WafMiddleware"
    else name
    for name in MIDDLEWARE  # noqa: F405
]
INSTALLED_APPS = [
    app
    for name in INSTALLED_APPS  # noqa: F405
    for app in (("django_slow_bot_visitors", name) if name == "django_waf" else (name,))
]
