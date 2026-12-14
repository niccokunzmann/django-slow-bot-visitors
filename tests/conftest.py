import types

import pytest
from django.core.cache import cache
from django_redis import get_redis_connection

from django_slow_bot_visitors import robots

# the start of an hour, so of every window: a window that ends during a test changes no count
CLOCK = 3600 * 500_000.0


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    """The counters see a time that stands still; tests that need another pass ``now``."""
    from django_slow_bot_visitors import counter

    monkeypatch.setattr(counter, "time", types.SimpleNamespace(time=lambda: CLOCK))


@pytest.fixture(autouse=True)
def empty():
    """Every test starts without counts and rules, and reads robots.txt again."""
    import django_waf.services.rule_engine as rule_engine

    get_redis_connection("default").flushall()
    robots.LOADED.clear()
    rule_engine._process_cache = None  # the rules of django-waf, kept in the process
    rule_engine._process_cache_version = -1
    yield
    cache.clear()
    rule_engine._process_cache = None
    rule_engine._process_cache_version = -1


def visit(client, path, address="203.0.113.9", agent="Mozilla/5.0", **extra):
    """A request of a visitor, through the nginx of the container (DJANGO_WAF_TRUSTED_PROXIES)."""
    return client.get(
        path, HTTP_X_FORWARDED_FOR=address, REMOTE_ADDR="127.0.0.1", HTTP_USER_AGENT=agent, **extra
    )
