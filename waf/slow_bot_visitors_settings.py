"""The settings of the tests of django-waf, with the middleware of django-slow-bot-visitors."""

from tests.settings import *  # noqa: F403

MIDDLEWARE = [
    "slow_bot_visitors.waf_middleware.WafMiddleware"
    if name == "django_waf.middleware.WafMiddleware"
    else name
    for name in MIDDLEWARE  # noqa: F405
]
