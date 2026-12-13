"""Counts requests in the cache of Django, in windows of time."""

from __future__ import annotations

import hashlib
import time

from django.core.cache import caches

from .rate import Rate


class WindowCounter:
    """Counts each key in fixed windows of the length of its rate.

    The key of an address is kept as a hash, so the cache holds no addresses.

    Args:
        cache: The name of the cache of Django.
        prefix: The start of the keys in the cache.
    """

    def __init__(self, cache: str = "default", prefix: str = "slow-bot-visitors") -> None:
        """Count in a cache.

        Args:
            cache: The name of the cache of Django.
            prefix: The start of the keys in the cache.
        """
        self.cache = caches[cache]
        self.prefix = prefix

    def key(self, name: str, key: str, rate: Rate, now: float) -> str:
        """The key in the cache of the window of now.

        Args:
            name: The name of what is counted.
            key: Whose requests.
            rate: The rate, whose window it is.
            now: The time.

        Returns:
            The key.
        """
        digest = hashlib.sha256(key.encode()).hexdigest()[:16]
        return f"{self.prefix}:{name}:{digest}:{int(now // rate.seconds)}"

    @staticmethod
    def wait(rate: Rate, now: float) -> int:
        """The seconds until the next window.

        Args:
            rate: The rate.
            now: The time.

        Returns:
            At least 1.
        """
        window = int(now // rate.seconds)
        return max(1, int((window + 1) * rate.seconds - now + 0.999))

    def reached(self, name: str, key: str, rate: Rate, now: float | None = None) -> int:
        """Whether the window is full, without counting.

        Args:
            name: The name of what is counted.
            key: Whose requests.
            rate: How many the window allows.
            now: The time, for tests; the clock without it.

        Returns:
            0 when one more is allowed, else the seconds until the next window.
        """
        now = time.time() if now is None else now
        count = self.cache.get(self.key(name, key, rate, now), 0)
        return self.wait(rate, now) if count >= rate.count else 0

    def hit(self, name: str, key: str, rate: Rate, now: float | None = None) -> int:
        """Count a request; say how long to wait when the window has too many.

        Args:
            name: The name of what is counted, such as a rule.
            key: Whose requests, such as an address, or ``all``.
            rate: How many the window allows.
            now: The time, for tests; the clock without it.

        Returns:
            0 when the request is allowed, else the seconds until the next window.
        """
        now = time.time() if now is None else now
        cache_key = self.key(name, key, rate, now)
        self.cache.add(cache_key, 0, timeout=rate.seconds + 1)
        try:
            count = self.cache.incr(cache_key)
        except ValueError:  # the window ended just now
            self.cache.set(cache_key, 1, timeout=rate.seconds + 1)
            count = 1
        return 0 if count <= rate.count else self.wait(rate, now)
