"""What a limit counts: which requests, for whom together, how many."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import TYPE_CHECKING

from .rate import Rate

if TYPE_CHECKING:
    from django.http import HttpRequest

ADDRESS, SHARED = "address", "shared"
KEYS = (ADDRESS, SHARED)
FIELDS = ("name", "rate", "key", "paths", "params", "methods")


@dataclass(frozen=True)
class Rule:
    """A limit of requests of visitors who are not signed in.

    A request counts when its method is one of ``methods``, its path matches one of ``paths``
    (all paths without them) and it has one of the query parameters ``params`` (any request
    without them).

    Attributes:
        name: The name, which keys the count; the busy page shows it.
        rate: How many requests a window allows.
        key: ``address``: each address of a visitor has its own count, private addresses none;
            ``shared``: all visitors together, for kinds of requests that a crawler on many
            addresses repeats, such as the columns of a table. ``shared`` keeps no address.
        paths: Patterns of the paths that count, searched with ``re.search``.
        params: Query parameters, one of which a request has to count.
        methods: The methods that count.
    """

    name: str
    rate: Rate
    key: str = ADDRESS
    paths: tuple[re.Pattern, ...] = ()
    params: tuple[str, ...] = ()
    methods: tuple[str, ...] = ("GET", "HEAD")

    @classmethod
    def of(cls, data: dict) -> Rule:
        """A rule of the setting.

        Args:
            data: ``name`` and ``rate`` (such as ``60/m``), else ``key``, ``paths``, ``params``,
                ``methods``.

        Returns:
            The rule.

        Raises:
            ValueError: A key is unknown or missing, or a value is wrong.

        Examples:
            >>> Rule.of({"name": "columns", "rate": "5/5s", "key": "shared", "params": ["col"]})
            Rule(name='columns', rate=Rate(count=5, seconds=5), key='shared', paths=(), \
params=('col',), methods=('GET', 'HEAD'))
        """
        unknown = sorted(set(data) - set(FIELDS))
        if unknown:
            raise ValueError(f"unknown keys of a rule: {', '.join(unknown)}")
        if not data.get("name") or not data.get("rate"):
            raise ValueError(f"a rule needs a name and a rate: {data!r}")
        key = data.get("key", ADDRESS)
        if key not in KEYS:
            raise ValueError(f"the key of the rule {data['name']!r} is {key!r}, not one of {KEYS}")
        return cls(
            name=str(data["name"]),
            rate=Rate.parse(data["rate"]),
            key=key,
            paths=tuple(re.compile(p) for p in data.get("paths", ())),
            params=tuple(data.get("params", ())),
            methods=tuple(m.upper() for m in data.get("methods", ("GET", "HEAD"))),
        )

    def counts(self, request: HttpRequest) -> bool:
        """Whether the rule counts a request.

        Args:
            request: The request.

        Returns:
            True if its method, path and query parameters match.
        """
        if request.method not in self.methods:
            return False
        if self.paths and not any(pattern.search(request.path) for pattern in self.paths):
            return False
        return not self.params or any(name in request.GET for name in self.params)
