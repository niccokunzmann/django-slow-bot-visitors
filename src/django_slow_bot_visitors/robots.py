"""The rules of the site's own robots.txt, with the patterns ``*`` and ``$``.

``urllib.robotparser`` compares only the starts of paths; crawlers such as those of Google and
Bing follow the patterns, and sites use them, such as ``Disallow: /projects/*/edit/``.
"""

from __future__ import annotations

import re
import time
from dataclasses import dataclass
from importlib import import_module
from pathlib import Path

REFRESH = 300  # seconds until the robots.txt of the site is read again


@dataclass(frozen=True)
class RobotsRules:
    """The groups of a robots.txt: for each agent, which paths it may and may not crawl.

    Attributes:
        groups: Each group: its agents in lower case and its rules (allowed, pattern).
    """

    groups: tuple[tuple[tuple[str, ...], tuple[tuple[bool, str], ...]], ...]

    @classmethod
    def parse(cls, text: str) -> RobotsRules:
        r"""Read a robots.txt.

        Args:
            text: Its text.

        Returns:
            Its rules.

        Examples:
            >>> rules = RobotsRules.parse("User-agent: *\nDisallow: /s/\nAllow: /s/badges/")
            >>> rules.allows("ExampleBot", "/s/x/"), rules.allows("ExampleBot", "/s/badges/a")
            (False, True)
        """
        groups: list[tuple[list[str], list[tuple[bool, str]]]] = []
        agents: list[str] = []
        rules: list[tuple[bool, str]] = []
        for raw in text.splitlines():
            line = raw.split("#", 1)[0].strip()
            if ":" not in line:
                continue
            field, value = (part.strip() for part in line.split(":", 1))
            field = field.lower()
            if field == "user-agent":
                if rules:  # a new group starts
                    groups.append((agents, rules))
                    agents, rules = [], []
                agents.append(value.lower())
            elif field in ("allow", "disallow") and agents and value:  # empty: allows all
                rules.append((field == "allow", value))
        if agents:
            groups.append((agents, rules))
        return cls(tuple((tuple(a), tuple(r)) for a, r in groups))

    def group(self, agent: str) -> tuple[tuple[bool, str], ...]:
        """The rules for an agent: of the group that names it, else of ``*``.

        Args:
            agent: The User-Agent of a request.

        Returns:
            The rules; none if no group applies.
        """
        lowered = agent.lower()
        named = [
            rules for agents, rules in self.groups for a in agents if a != "*" and a in lowered
        ]
        if named:
            return tuple(rule for rules in named for rule in rules)
        return tuple(rule for agents, rules in self.groups if "*" in agents for rule in rules)

    def allows(self, agent: str, path: str) -> bool:
        r"""Whether the robots.txt allows an agent to crawl a path.

        The longest pattern that matches decides; with two as long, Allow.

        Args:
            agent: The User-Agent.
            path: The path with its query, such as ``/s/x/?page=2``.

        Returns:
            True if it may crawl it.

        Examples:
            >>> text = "User-agent: *\nDisallow: /p/*/edit/\nDisallow: /*?step="
            >>> rules = RobotsRules.parse(text)
            >>> [rules.allows("bot", p) for p in ("/p/a/edit/", "/p/a/", "/p/a/?step=2")]
            [False, True, False]
        """
        best, allowed = -1, True
        for allow, pattern in self.group(agent):
            if matches(pattern, path) and (len(pattern) > best or (len(pattern) == best and allow)):
                best, allowed = len(pattern), allow
        return allowed

    @classmethod
    def of_site(cls, source: str) -> RobotsRules:
        """The rules of the site's robots.txt, read again every :data:`REFRESH` seconds.

        Args:
            source: The dotted path of a function without arguments that returns the text,
                such as ``mysite.robots.text``, or the path of the file.

        Returns:
            The rules.
        """
        now = time.monotonic()
        found = LOADED.get(source)
        if found is None or now - found[0] > REFRESH:
            found = (now, cls.parse(read(source)))
            LOADED[source] = found
        return found[1]


LOADED: dict[str, tuple[float, RobotsRules]] = {}


def read(source: str) -> str:
    """The text of a robots.txt.

    Args:
        source: The dotted path of a function that returns it, or the path of its file.

    Returns:
        The text.
    """
    path = Path(source)
    if "/" in source or path.suffix == ".txt":
        return path.read_text(encoding="utf-8")
    module, _dot, name = source.rpartition(".")
    return str(getattr(import_module(module), name)())


def matches(pattern: str, path: str) -> bool:
    """Whether a pattern of a robots.txt matches a path.

    Args:
        pattern: Such as ``/s/``, ``/p/*/edit/`` or ``/*.json$``.
        path: The path with its query.

    Returns:
        True if the path starts as the pattern says.

    Examples:
        >>> matches("/*.json$", "/a.json"), matches("/*.json$", "/a.json?x"), matches("/s/", "/s/a")
        (True, False, True)
    """
    end = pattern.endswith("$")
    body = pattern[:-1] if end else pattern
    regex = ".*".join(re.escape(part) for part in body.split("*"))
    return re.match(regex + ("$" if end else ""), path) is not None
