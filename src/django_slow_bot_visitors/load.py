"""Whether the site is under heavy load: many slow answers in the last minute."""

from __future__ import annotations

import time

from django.core.cache import caches

from .config import Config


class Load:
    """Measures the answers of the site and says when it is under heavy load.

    Each answer that takes ``LOAD_SLOW_SECONDS`` or longer is counted in the cache that all
    processes share, per minute. When a minute has ``LOAD_SLOW_PER_MINUTE`` of them, the site
    is under heavy load for ``LOAD_HOLD_SECONDS``: then
    :class:`~django_slow_bot_visitors.waf_middleware.WafMiddleware` asks every visitor who is
    not signed in to solve the puzzle of django-waf first, whoever they are. Crawlers that use
    a new address for every request get past every limit per address, but not past the puzzle.
    ``LOAD_SLOW_PER_MINUTE`` of 0, the default, turns it off.

    Args:
        config: The configuration; that of the settings if None.
    """

    def __init__(self, config: Config | None = None) -> None:
        """Measure with the cache and the numbers of the configuration.

        Args:
            config: The configuration; that of the settings if None.
        """
        self.config = config or Config.current()
        self.cache = caches[self.config.cache]
        self.prefix = f"{self.config.key_prefix}:load"

    @property
    def on(self) -> bool:
        """Whether the load is measured at all (``LOAD_SLOW_PER_MINUTE`` above 0)."""
        return self.config.enabled and self.config.load_slow_per_minute > 0

    def minute_key(self, now: float) -> str:
        """The key of the count of slow answers of the minute of now.

        Args:
            now: The time.

        Returns:
            The key in the cache.
        """
        return f"{self.prefix}:slow:{int(now // 60)}"

    def record(self, seconds: float, now: float | None = None) -> None:
        """Count an answer if it was slow.

        A cache that fails is ignored: the site answers on.

        Args:
            seconds: How long the answer took.
            now: The time, now if None.
        """
        if not self.on or seconds < self.config.load_slow_seconds:
            return
        key = self.minute_key(time.time() if now is None else now)
        try:
            self.cache.add(key, 0, 120)
            if self.cache.incr(key) >= self.config.load_slow_per_minute:
                # at once, not at the next look: a new minute starts at 0 again
                self.cache.set(f"{self.prefix}:heavy", 1, self.config.load_hold_seconds)
        except Exception:  # noqa: S110 (measuring never stops an answer)
            pass

    def heavy(self, now: float | None = None) -> bool:
        """Whether the site is under heavy load now.

        Args:
            now: The time, now if None.

        Returns:
            True while a minute had too many slow answers, and ``LOAD_HOLD_SECONDS`` after.
        """
        if not self.on:
            return False
        now = time.time() if now is None else now
        try:
            if self.cache.get(f"{self.prefix}:heavy"):
                return True
            slow = self.cache.get(self.minute_key(now)) or 0
            if slow >= self.config.load_slow_per_minute:
                self.cache.set(f"{self.prefix}:heavy", 1, self.config.load_hold_seconds)
                return True
        except Exception:  # without the cache, nobody is held up
            return False
        return False
