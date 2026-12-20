"""The setting ``SLOW_BOT_VISITORS``, read once and again when it changes (such as in tests)."""

from __future__ import annotations

import functools
import re
from dataclasses import dataclass, field

from django.conf import settings
from django.core.signals import setting_changed

from .address import PRIVATE
from .rule import Rule

# agents that say they are crawlers; those of LINK_PREVIEW pass
CRAWLER_AGENTS = r"bot|crawl|spider|slurp|indexer|scraper|archiver|scrapy"
# link previews of chats and social networks: one request for a link that people share
LINK_PREVIEW_AGENTS = (
    r"facebookexternalhit|twitterbot|slackbot|discordbot|linkedinbot|telegrambot|whatsapp"
    r"|mastodon|bluesky|redditbot|iframely|embedly|matrix|skypeuripreview"
)
# addresses for programs, never challenged with JavaScript: they are limited instead
CHALLENGE_EXEMPT_PATHS = (r"\.json$", r"\.txt$", r"\.xml$", r"\.ics$", r"^/api/")
# paths that every site serves cheaply, never limited
EXEMPT_PATHS = (r"^/static/", r"^/favicon\.ico$", r"^/robots\.txt$")
KEYS = (
    "ENABLED",
    "PRIVATE_NETWORKS",
    "EXEMPT_PATHS",
    "CHALLENGE_EXEMPT_PATHS",
    "SIGNED_IN_PASS",
    "RULES",
    "CRAWLER_AGENTS",
    "LINK_PREVIEW_AGENTS",
    "ROBOTS",
    "SIGN_IN_URL",
    "TEMPLATE",
    "RESPOND",
    "CACHE",
    "KEY_PREFIX",
    "LOAD_SLOW_SECONDS",
    "LOAD_SLOW_PER_MINUTE",
    "LOAD_HOLD_SECONDS",
)


@dataclass(frozen=True)
class Config:
    """What the guards do, from the setting ``SLOW_BOT_VISITORS`` (a dict of these keys).

    Attributes:
        enabled: ``ENABLED``: False turns both guards off.
        private_networks: ``PRIVATE_NETWORKS``: addresses never limited per address.
        exempt_paths: ``EXEMPT_PATHS``: patterns of paths that no rule counts, such as the
            sign in, so that a visitor who is refused can sign in.
        challenge_exempt_paths: ``CHALLENGE_EXEMPT_PATHS``: patterns of paths for programs, such
            as JSON, that django-waf never challenges with JavaScript
            (:class:`~django_slow_bot_visitors.waf_middleware.WafMiddleware`): the rules limit them.
        signed_in_pass: ``SIGNED_IN_PASS``: people who are signed in pass django-waf too, not
            only its staff.
        rules: ``RULES``: the limits, each a dict of :meth:`Rule.of`.
        crawler_agents: ``CRAWLER_AGENTS``: the pattern of the agents of crawlers, besides
            those that django-waf classifies as crawlers, bots or libraries.
        link_preview_agents: ``LINK_PREVIEW_AGENTS``: crawlers that always pass.
        robots: ``ROBOTS``: the site's robots.txt: the dotted path of a function without
            arguments that returns its text, or the path of its file; None: no crawler guard.
        sign_in_url: ``SIGN_IN_URL``: the page of signing in; the page of a refusal links it.
        template: ``TEMPLATE``: the template of the page of a refusal (403 or 429), with
            ``refusal`` (:class:`~django_slow_bot_visitors.refusal.Refusal`) and ``sign_in_url``.
        respond: ``RESPOND``: the dotted path of a function ``(request, refusal)`` that answers
            a refusal, such as with the site's own errors; the page of ``TEMPLATE`` without it.
        cache: ``CACHE``: the cache of Django that counts.
        key_prefix: ``KEY_PREFIX``: the start of the keys in the cache.
        load_slow_seconds: ``LOAD_SLOW_SECONDS``: an answer that takes so long is slow.
        load_slow_per_minute: ``LOAD_SLOW_PER_MINUTE``: so many slow answers in a minute put
            the site under heavy load (:class:`~django_slow_bot_visitors.load.Load`); 0 never.
        load_hold_seconds: ``LOAD_HOLD_SECONDS``: how long the heavy load lasts after.
    """

    enabled: bool = True
    private_networks: tuple[str, ...] = PRIVATE
    exempt_paths: tuple[re.Pattern, ...] = field(
        default_factory=lambda: tuple(re.compile(p) for p in EXEMPT_PATHS)
    )
    challenge_exempt_paths: tuple[re.Pattern, ...] = field(
        default_factory=lambda: tuple(re.compile(p) for p in CHALLENGE_EXEMPT_PATHS)
    )
    signed_in_pass: bool = True
    rules: tuple[Rule, ...] = ()
    crawler_agents: re.Pattern = re.compile(CRAWLER_AGENTS, re.IGNORECASE)
    link_preview_agents: re.Pattern = re.compile(LINK_PREVIEW_AGENTS, re.IGNORECASE)
    robots: str | None = None
    sign_in_url: str = "/accounts/login/"
    template: str = "django_slow_bot_visitors/refused.html"
    respond: str = ""
    cache: str = "default"
    key_prefix: str = "slow-bot-visitors"
    load_slow_seconds: float = 5.0
    load_slow_per_minute: int = 0
    load_hold_seconds: int = 600

    @classmethod
    def of(cls, data: dict) -> Config:
        """The configuration of a setting.

        Args:
            data: The setting, such as ``{"RULES": [{"name": "pages", "rate": "60/m"}]}``.

        Returns:
            The configuration; the defaults where the setting has no key.

        Raises:
            ValueError: An unknown key, or a value that is wrong.

        Examples:
            >>> Config.of({"RULES": [{"name": "pages", "rate": "60/m"}]}).rules[0].name
            'pages'
        """
        unknown = sorted(set(data) - set(KEYS))
        if unknown:
            raise ValueError(f"unknown keys of SLOW_BOT_VISITORS: {', '.join(unknown)}")
        fields: dict = {}
        simple = {
            "ENABLED": "enabled",
            "ROBOTS": "robots",
            "SIGN_IN_URL": "sign_in_url",
            "TEMPLATE": "template",
            "RESPOND": "respond",
            "CACHE": "cache",
            "KEY_PREFIX": "key_prefix",
        }
        for key, name in simple.items():
            if key in data:
                fields[name] = data[key]
        for key, name, kind in (
            ("LOAD_SLOW_SECONDS", "load_slow_seconds", float),
            ("LOAD_SLOW_PER_MINUTE", "load_slow_per_minute", int),
            ("LOAD_HOLD_SECONDS", "load_hold_seconds", int),
        ):
            if key in data:
                value = kind(data[key])
                if value < 0:
                    raise ValueError(f"{key} of SLOW_BOT_VISITORS is below 0: {value}")
                fields[name] = value
        if "PRIVATE_NETWORKS" in data:
            fields["private_networks"] = tuple(data["PRIVATE_NETWORKS"])
        if "EXEMPT_PATHS" in data:
            fields["exempt_paths"] = tuple(re.compile(p) for p in data["EXEMPT_PATHS"])
        if "SIGNED_IN_PASS" in data:
            fields["signed_in_pass"] = bool(data["SIGNED_IN_PASS"])
        if "CHALLENGE_EXEMPT_PATHS" in data:
            fields["challenge_exempt_paths"] = tuple(
                re.compile(p) for p in data["CHALLENGE_EXEMPT_PATHS"]
            )
        if "RULES" in data:
            fields["rules"] = tuple(Rule.of(rule) for rule in data["RULES"])
            names = [rule.name for rule in fields["rules"]]
            if len(names) != len(set(names)):
                raise ValueError("the names of the RULES of SLOW_BOT_VISITORS are not unique")
        for key, name in (
            ("CRAWLER_AGENTS", "crawler_agents"),
            ("LINK_PREVIEW_AGENTS", "link_preview_agents"),
        ):
            if key in data:
                fields[name] = re.compile(data[key], re.IGNORECASE)
        return cls(**fields)

    @staticmethod
    @functools.cache
    def current() -> Config:
        """The configuration of the settings of the site, read once.

        Returns:
            The configuration of ``settings.SLOW_BOT_VISITORS``; the defaults without it.
        """
        return Config.of(getattr(settings, "SLOW_BOT_VISITORS", {}))

    def no_challenge(self, path: str) -> bool:
        """Whether django-waf may not challenge a path with JavaScript.

        Args:
            path: The path of a request.

        Returns:
            True for the paths of programs, such as ``/projects/x.json``.
        """
        return any(pattern.search(path) for pattern in self.challenge_exempt_paths)

    def exempt(self, path: str) -> bool:
        """Whether no rule counts a path.

        Args:
            path: The path of a request.

        Returns:
            True if one of the exempt patterns matches it.
        """
        return any(pattern.search(path) for pattern in self.exempt_paths)


def forget(setting: str, **kwargs: object) -> None:
    """Read the configuration again when the setting changes, such as in a test.

    Args:
        setting: The name of the setting that changed.
        **kwargs: The rest of the signal.
    """
    if setting == "SLOW_BOT_VISITORS":
        Config.current.cache_clear()


setting_changed.connect(forget)
