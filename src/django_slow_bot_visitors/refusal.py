"""Why a request is refused: what the page of the refusal and the site's own errors show."""

from __future__ import annotations

from dataclasses import dataclass

CRAWLER, LIMIT, ACTION, BLOCKED = "crawler", "limit", "action", "blocked"


@dataclass(frozen=True)
class Refusal:
    """A refused request.

    Attributes:
        kind: ``crawler`` (403: robots.txt forbids the path to the agent), ``blocked`` (403: a
            rule of django-waf), ``limit`` (429: a rule of requests, also django-waf's limits) or
            ``action`` (429: an :class:`~django_slow_bot_visitors.action_limit.ActionLimit`).
        name: The rule or the action, such as ``pages-minute``; "" for a crawler.
        retry_after: The seconds until it is allowed again; 0 for a crawler.
        address: The counted address; "" when none was counted, such as for ``shared`` rules.
        rate: The rate, such as ``60/m``; "" for a crawler.
    """

    kind: str
    name: str = ""
    retry_after: int = 0
    address: str = ""
    rate: str = ""

    @property
    def status(self) -> int:
        """The status of the answer: 403 for a crawler, else 429."""
        return 403 if self.kind in (CRAWLER, BLOCKED) else 429
