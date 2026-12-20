"""django-waf for sites whose addresses for programs, such as JSON, are never challenged."""

from __future__ import annotations

import time
from typing import TYPE_CHECKING

from django.http import HttpResponseRedirect
from django_waf.middleware import WafMiddleware as Base

from .config import Config
from .load import Load

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse


class WafMiddleware(Base):
    """The middleware of django-waf, without its challenge on ``CHALLENGE_EXEMPT_PATHS``.

    django-waf challenges suspicious visitors with a puzzle in JavaScript, which programs that
    read JSON cannot solve. On those paths, a challenge lets the request through to the rules of
    :class:`~django_slow_bot_visitors.visitor_guard.VisitorGuard`, which limit it; blocks and the
    limits of django-waf stay. People who are signed in pass django-waf (``SIGNED_IN_PASS``), as
    they pass the guards: django-waf itself lets only its staff pass. For that, it comes after
    the ``AuthenticationMiddleware`` (check E004). Use it in place of
    ``django_waf.middleware.WafMiddleware``.

    It also measures how long each answer takes (:class:`~django_slow_bot_visitors.load.Load`).
    Under heavy load, every visitor who is not signed in solves the puzzle first, on the pages
    for people (GET and HEAD), whatever django-waf thinks of them; the puzzle says that the
    site is under heavy load. Who solved it has the cookie of django-waf and goes on, as long
    as the limits per address and the crawler guard let them.
    """

    def __call__(self, request: HttpRequest) -> HttpResponse:
        """Let people who are signed in pass; django-waf looks at everybody else.

        Args:
            request: The request.

        Returns:
            The answer.
        """
        started = time.monotonic()
        response = self.answer(request)
        Load().record(time.monotonic() - started)
        return response

    def answer(self, request: HttpRequest) -> HttpResponse:
        """The answer: signed in, the puzzle under heavy load, or what django-waf says.

        Args:
            request: The request.

        Returns:
            The answer.
        """
        user = getattr(request, "user", None)
        config = Config.current()
        signed_in = user is not None and user.is_authenticated
        if config.enabled and config.signed_in_pass and signed_in:
            return self._get_response(request)
        if not signed_in and self.puzzle_first(request, config):
            challenge, _verify = self._get_challenge_paths()
            return HttpResponseRedirect(f"{challenge}?next={request.get_full_path()}")
        return super().__call__(request)

    def puzzle_first(self, request: HttpRequest, config: Config) -> bool:
        """Whether a visitor solves the puzzle first because the site is under heavy load.

        Not for the paths of programs, the exempt paths, the puzzle itself, other methods than
        GET and HEAD, or a visitor who solved it already.

        Args:
            request: The request of a visitor who is not signed in.
            config: The configuration.

        Returns:
            True to send the visitor to the puzzle.
        """
        from django_waf import conf
        from django_waf.middleware import _extract_ip
        from django_waf.services.challenge_service import validate_pass_cookie

        if not conf.DJANGO_WAF_ENABLED or request.method not in ("GET", "HEAD"):
            return False
        path = request.path_info
        if config.no_challenge(path) or config.exempt(path):
            return False
        if any(path.startswith(prefix) for prefix in conf.DJANGO_WAF_EXEMPT_PATHS):
            return False
        try:
            challenge, verify = self._get_challenge_paths()
        except Exception:  # without the puzzle, nobody is held up
            return False
        if path.startswith((challenge, verify)) or not Load(config).heavy():
            return False
        address = _extract_ip(request)
        cookie = request.COOKIES.get("waf_pass", "")
        return not (address and cookie and validate_pass_cookie(cookie, address))

    def _handle_verdict(
        self,
        request: HttpRequest,
        result: object,
        ip_address: str,
        user_agent: str,
        path: str,
        redis_client: object,
    ) -> HttpResponse:
        """Answer the verdict of django-waf; a challenge of a path for programs passes.

        Args:
            request: The request.
            result: The ``EvaluationResult`` of django-waf.
            ip_address: The address of the visitor.
            user_agent: Its User-Agent.
            path: The path.
            redis_client: The client of Redis of django-waf.

        Returns:
            The answer.
        """
        from django_waf.enums import Verdict

        if result.verdict == Verdict.CHALLENGED and Config.current().no_challenge(path):
            return self._get_response(request)
        return super()._handle_verdict(request, result, ip_address, user_agent, path, redis_client)
