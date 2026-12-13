"""Crawlers may not crawl what the site's own robots.txt forbids them."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .config import Config
from .refusal import CRAWLER, Refusal
from .refusal_page import RefusalPage
from .robots import RobotsRules

if TYPE_CHECKING:
    from collections.abc import Callable

    from django.http import HttpRequest, HttpResponse


class CrawlerGuard:
    """Middleware: a crawler on a path that robots.txt forbids it is refused with 403.

    A crawler is an agent that django-waf classifies as a crawler, a bot or a library (such as
    ``curl``), or that matches ``CRAWLER_AGENTS``; those of ``LINK_PREVIEW_AGENTS`` pass. The
    rules are those of the site's robots.txt (``ROBOTS``); without it, the guard does nothing.
    Signed-in people pass. Put it early, after the ``AuthenticationMiddleware``.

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
        """Refuse a crawler where robots.txt forbids it, else answer.

        Args:
            request: The request.

        Returns:
            The answer.
        """
        config = Config.current()
        if self.refuses(request, config):
            return RefusalPage.answer(request, Refusal(CRAWLER), config)
        return self.get_response(request)

    @staticmethod
    def refuses(request: HttpRequest, config: Config) -> bool:
        """Whether a request is of a crawler where robots.txt forbids it.

        Args:
            request: The request.
            config: The configuration.

        Returns:
            True to refuse it.
        """
        if not config.enabled or not config.robots:
            return False
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            return False
        agent = request.META.get("HTTP_USER_AGENT", "")
        if not is_crawler(agent, config) or config.link_preview_agents.search(agent):
            return False
        return not RobotsRules.of_site(config.robots).allows(agent, request.get_full_path())


CRAWLING = ("crawler", "bot", "library")  # the classes of django-waf's classify_ua that crawl


def is_crawler(agent: str, config: Config) -> bool:
    """Whether a User-Agent is of a program that crawls.

    Args:
        agent: The User-Agent.
        config: The configuration, with ``CRAWLER_AGENTS``.

    Returns:
        True for crawlers, bots and libraries such as ``python-requests``.

    Examples:
        >>> config = Config()
        >>> [is_crawler(a, config) for a in ("curl/8.5", "Mozilla/5.0 (X11) Firefox/140.0")]
        [True, False]
    """
    from django_waf.services.ua_analyser import classify_ua

    return classify_ua(agent) in CRAWLING or bool(config.crawler_agents.search(agent))
