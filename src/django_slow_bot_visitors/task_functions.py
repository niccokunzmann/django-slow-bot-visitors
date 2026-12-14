"""The tasks of django-waf as plain functions, without Celery, which costs memory in every process.

django-waf decorates its tasks with Celery's ``shared_task`` and imports Celery in its settings
whenever it is installed: about 8 MB more in each process of a site. Without Celery, the
:class:`~django_slow_bot_visitors.schedule.Schedule` calls the tasks as functions through a
stand-in of ``celery`` that only has ``shared_task``; django-waf then sees no Celery anywhere else.
"""

from __future__ import annotations

import functools
import importlib
import sys
import types
from collections.abc import Callable
from types import ModuleType


def shared_task(*arguments: object, **options: object) -> Callable:
    """Celery's decorator, as a plain function: ``@shared_task`` and ``@shared_task(bind=True)``.

    Args:
        *arguments: The function, when used without parentheses.
        **options: The options of Celery; ``bind`` passes the task as its first argument.

    Returns:
        The function, or the decorator.

    >>> @shared_task(bind=True)
    ... def task(self):
    ...     return self is task
    >>> task()
    True
    """

    def decorate(function: Callable) -> Callable:
        if not options.get("bind"):
            return function

        @functools.wraps(function)
        def bound(*args: object, **kwargs: object) -> object:
            return function(bound, *args, **kwargs)

        return bound

    if len(arguments) == 1 and callable(arguments[0]) and not options:
        return arguments[0]
    return decorate


def stand_in() -> ModuleType:
    """A module ``celery`` with nothing but :func:`shared_task`.

    Returns:
        The module.
    """
    module = types.ModuleType("celery", "A stand-in of Celery: the tasks are plain functions.")
    module.shared_task = shared_task
    return module


def waf_tasks() -> ModuleType:
    """``django_waf.tasks``, with Celery if it is installed, else with :func:`stand_in`.

    Returns:
        The module of the tasks.
    """
    try:
        import celery  # noqa: F401, the real one, when it is installed
    except ImportError:
        sys.modules.setdefault("celery", stand_in())
    return importlib.import_module("django_waf.tasks")
