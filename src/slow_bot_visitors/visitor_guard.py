"""Limits of the requests of visitors who are not signed in."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .address import ClientAddress
from .config import Config
from .counter import WindowCounter
from .refusal import LIMIT, Refusal
from .refusal_page import RefusalPage
from .rule import ADDRESS

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest, HttpResponse

    from .rule import Rule


class VisitorGuard:
    """Middleware: the rules (``RULES``) count the requests of visitors who are not signed in.

    Every rule that counts a request counts it, also when another one refuses it: a program that
    goes on stays refused. Over a rule, the request is refused with 429 before its view runs.
    Paths of ``EXEMPT_PATHS`` are never counted, nor private addresses for rules per address.
    Put it after the ``AuthenticationMiddleware``.

    Args:
        get_response: The rest of the middlewares and the view.
    """

    def __init__(self, get_response: Callable[[HttpRequest], HttpResponse]) -> None:
        """Guard the views.

        Args:
            get_response: The rest of the middlewares and the view.
        """
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Count the request; refuse it over a rule, else answer.

        Args:
            request: The request.

        Returns:
            The answer.
        """
        config = Config.current()
        refusal = self.refusal(request, config)
        if refusal is not None:
            return RefusalPage.answer(request, refusal, config)
        return self.get_response(request)

    @staticmethod
    def refusal(request: HttpRequest, config: Config) -> Refusal | None:
        """Count a request by every rule that counts it.

        Args:
            request: The request.
            config: The configuration.

        Returns:
            The refusal of the rule that waits longest; None if the request is allowed.
        """
        if not config.enabled or not config.rules or config.exempt(request.path):
            return None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            return None
        addresses = ClientAddress(config.private_networks)
        address = addresses.of(request)
        counter = WindowCounter(config.cache, config.key_prefix)
        refused: list[tuple[Rule, int]] = []
        for rule in config.rules:
            if not rule.counts(request):
                continue
            if rule.key == ADDRESS and addresses.is_private(address):
                continue
            wait = counter.hit(rule.name, address if rule.key == ADDRESS else "all", rule.rate)
            if wait:
                refused.append((rule, wait))
        if not refused:
            return None
        rule, wait = max(refused, key=lambda found: found[1])
        return Refusal(
            LIMIT,
            name=rule.name,
            retry_after=wait,
            address=address if rule.key == ADDRESS else "",
            rate=f"{rule.rate.count}/{rule.rate.seconds}s",
        )
