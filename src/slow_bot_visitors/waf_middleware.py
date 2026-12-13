"""django-waf for sites whose addresses for programs, such as JSON, are never challenged."""

from __future__ import annotations

from typing import TYPE_CHECKING

from django_waf.middleware import WafMiddleware as Base

from .config import Config

if TYPE_CHECKING:
    from django.http import HttpRequest, HttpResponse


class WafMiddleware(Base):
    """The middleware of django-waf, without its challenge on ``CHALLENGE_EXEMPT_PATHS``.

    django-waf challenges suspicious visitors with a puzzle in JavaScript, which programs that
    read JSON cannot solve. On those paths, a challenge lets the request through to the rules of
    :class:`~slow_bot_visitors.visitor_guard.VisitorGuard`, which limit it; blocks and the limits
    of django-waf stay. Use it in place of ``django_waf.middleware.WafMiddleware``.
    """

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
