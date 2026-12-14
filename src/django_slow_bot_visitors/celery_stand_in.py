"""A plugin of pytest: without Celery, the tests of django-waf use its stand-in.

``python -m django_slow_bot_visitors.testsuite`` loads it
(``-p django_slow_bot_visitors.celery_stand_in``), so that the tasks of django-waf are tested as
a site without Celery runs them. The tests of the schedule of Celery Beat are skipped then: they
need Celery itself, which such a site does not use.
"""

from __future__ import annotations

import sys

import pytest

from .task_functions import stand_in

# the tests of django-waf that need the real Celery
NEEDS_CELERY = ("TestCeleryBeatScheduleDefault::test_contains_an_entry_for_every_periodic_task",)

try:
    import celery  # noqa: F401, the real one, when it is installed

    STAND_IN = False
except ImportError:
    sys.modules.setdefault("celery", stand_in())
    STAND_IN = True


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Skip the tests that need the real Celery while its stand-in is used.

    Args:
        items: The tests.
    """
    if not STAND_IN:
        return
    skip = pytest.mark.skip(reason="needs Celery (Celery Beat); the site runs without it")
    for item in items:
        if item.nodeid.endswith(NEEDS_CELERY):
            item.add_marker(skip)
