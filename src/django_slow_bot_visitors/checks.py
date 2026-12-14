"""Django's checks of the setting ``SLOW_BOT_VISITORS`` and of the order of the middlewares."""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

from django.conf import settings
from django.core.checks import Error, register

from .config import Config

AUTH = "django.contrib.auth.middleware.AuthenticationMiddleware"
GUARDS = (
    "django_slow_bot_visitors.crawler_guard.CrawlerGuard",
    "django_slow_bot_visitors.visitor_guard.VisitorGuard",
)
WAF = "django_slow_bot_visitors.waf_middleware.WafMiddleware"


@register()
def check_setting(**kwargs: object) -> list[Error]:
    """The setting can be read, and its robots.txt and answer exist.

    Args:
        **kwargs: Of Django.

    Returns:
        The errors.
    """
    try:
        config = Config.of(getattr(settings, "SLOW_BOT_VISITORS", {}))
    except (ValueError, TypeError, KeyError) as error:
        return [Error(f"SLOW_BOT_VISITORS: {error}", id="django_slow_bot_visitors.E001")]
    errors = []
    if config.robots and not found(config.robots):
        errors.append(
            Error(
                f"SLOW_BOT_VISITORS: ROBOTS {config.robots!r} is no file nor function",
                id="django_slow_bot_visitors.E002",
            )
        )
    if config.respond and not found(config.respond):
        errors.append(
            Error(
                f"SLOW_BOT_VISITORS: RESPOND {config.respond!r} is no function",
                id="django_slow_bot_visitors.E003",
            )
        )
    return errors


@register()
def check_middleware(**kwargs: object) -> list[Error]:
    """The guards come after the ``AuthenticationMiddleware``, which says who signed in.

    So does the middleware of django-waf of this package, if people who are signed in pass it
    (``SIGNED_IN_PASS``).

    Args:
        **kwargs: Of Django.

    Returns:
        The errors.
    """
    middleware = list(getattr(settings, "MIDDLEWARE", []))
    errors = []
    try:
        signed_in_pass = Config.current().signed_in_pass
    except (TypeError, ValueError):  # a wrong setting: check_setting says so
        signed_in_pass = True
    guards = GUARDS + ((WAF,) if signed_in_pass else ())
    for guard in guards:
        if guard in middleware and (
            AUTH not in middleware or middleware.index(guard) < middleware.index(AUTH)
        ):
            errors.append(Error(f"{guard} comes after {AUTH}", id="django_slow_bot_visitors.E004"))
    return errors


@register()
def check_apps(**kwargs: object) -> list[Error]:
    """This app comes before django_waf, so that its page of the challenge replaces django-waf's.

    Args:
        **kwargs: Of Django.

    Returns:
        The errors.
    """
    apps = [app.split(".apps.")[0] for app in getattr(settings, "INSTALLED_APPS", [])]
    if (
        "django_waf" in apps
        and "django_slow_bot_visitors" in apps
        and apps.index("django_slow_bot_visitors") > apps.index("django_waf")
    ):
        return [
            Error(
                "django_slow_bot_visitors comes before django_waf in INSTALLED_APPS: its page of "
                "the challenge is translated and works without inline JavaScript",
                id="django_slow_bot_visitors.E005",
            )
        ]
    return []


def found(source: str) -> bool:
    """Whether a file or a dotted path of a function exists.

    Args:
        source: A path of a file, or such as ``mysite.robots.text``.

    Returns:
        True if it exists.
    """
    if "/" in source or source.endswith(".txt"):
        return Path(source).is_file()
    module, _dot, name = source.rpartition(".")
    try:
        return callable(getattr(import_module(module), name, None))
    except ImportError:
        return False
