"""The answers of django-waf, as the pages of refusals of the site.

Set them as ``DJANGO_WAF_BLOCK_RESPONSE_HANDLER`` and ``DJANGO_WAF_THROTTLE_RESPONSE_HANDLER``, so
that a request that django-waf refuses gets the same page, or the site's own answer
(``RESPOND``), as one that the guards of this package refuse.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .address import ClientAddress
from .config import Config
from .refusal import BLOCKED, LIMIT, Refusal
from .refusal_page import RefusalPage

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse

BLOCK_HANDLER = "django_slow_bot_visitors.waf_handlers.blocked"
THROTTLE_HANDLER = "django_slow_bot_visitors.waf_handlers.throttled"


def blocked(request: HttpRequest, result: object) -> HttpResponse:
    """The answer to a request that a rule of django-waf blocks: 403.

    Args:
        request: The request.
        result: The ``EvaluationResult`` of django-waf.

    Returns:
        The page of the refusal.
    """
    refusal = Refusal(BLOCKED, name="waf", address=ClientAddress.of(request))
    return RefusalPage.answer(request, refusal, Config.current())


def throttled(request: HttpRequest, result: object) -> HttpResponse:
    """The answer to a request over a rate limit of django-waf: 429 with ``Retry-After``.

    Args:
        request: The request.
        result: The ``EvaluationResult`` of django-waf, with ``retry_after`` and ``window``.

    Returns:
        The page of the refusal.
    """
    window = getattr(result, "window", None) or "rate"
    refusal = Refusal(
        LIMIT,
        name=f"waf-{window}",
        retry_after=int(getattr(result, "retry_after", None) or 60),
        address=ClientAddress.of(request),
    )
    return RefusalPage.answer(request, refusal, Config.current())
