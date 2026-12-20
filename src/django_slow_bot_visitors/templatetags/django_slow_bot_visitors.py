"""``{% load django_slow_bot_visitors %}``: the tags of the pages of the package."""

from urllib.parse import urlencode

from django import template

from django_slow_bot_visitors.config import Config

register = template.Library()


@register.simple_tag
def sign_in_url(next_url: str = "") -> str:
    """The address of signing in (``SIGN_IN_URL``), which leads back to a page.

    Args:
        next_url: The page to go to after signing in.

    Returns:
        The address, such as ``/accounts/login/?next=/projects/``.
    """
    base = Config.current().sign_in_url
    return f"{base}?{urlencode({'next': next_url})}" if next_url else base


@register.simple_tag
def heavy_load() -> bool:
    """Whether the site is under heavy load now (:class:`~django_slow_bot_visitors.load.Load`).

    Returns:
        True under heavy load; the puzzle then says so.
    """
    from django_slow_bot_visitors.load import Load

    return Load().heavy()
