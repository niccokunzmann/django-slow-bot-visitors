"""The regular work of django-waf without a worker of Celery: run what is due, from any clock."""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass

from django.core.cache import caches

from .task_functions import waf_tasks

logger = logging.getLogger(__name__)

# the tasks of django-waf (django_waf.tasks) and how often they run, in seconds, as django-waf
# schedules them for Celery Beat; not the threat feed and its telemetry (other sites), the GeoIP
# database (a download), the blocklist of nginx and the log of nginx (files of nginx)
TASKS = (
    ("flush_rule_hit_counts", 5 * 60),
    ("detect_anomalies", 15 * 60),  # crawlers, also on many addresses -> rules
    ("expire_rules", 30 * 60),
    ("probe_detectors", 3600),
    ("update_ip_reputation", 6 * 3600),
    ("prune_request_logs", 24 * 3600),  # the addresses in the log, after its retention
    ("prune_challenge_tokens", 24 * 3600),
    ("prune_stale_rules", 24 * 3600),
)


@dataclass(frozen=True)
class Schedule:
    """Runs the tasks of django-waf that are due; the cache remembers when each ran.

    The tasks are called as functions, in the process that calls :meth:`run_due`: no worker and
    no broker of Celery, and without Celery installed
    (:mod:`~django_slow_bot_visitors.task_functions`). A site calls :meth:`run_due` often, such as
    every minute from its worker, or runs ``manage.py django_slow_bot_visitors_tasks`` from cron.

    Attributes:
        tasks: The names of the tasks in ``django_waf.tasks`` and their intervals in seconds.
        cache: The cache of Django that remembers the last runs.
        prefix: The start of the keys in the cache.
    """

    tasks: tuple[tuple[str, int], ...] = TASKS
    cache: str = "default"
    prefix: str = "slow-bot-visitors:task"

    def key(self, name: str) -> str:
        """The key of the last run of a task.

        Args:
            name: The task.

        Returns:
            The key in the cache.

        >>> Schedule().key("detect_anomalies")
        'slow-bot-visitors:task:detect_anomalies'
        """
        return f"{self.prefix}:{name}"

    def due(self, now: float | None = None) -> list[str]:
        """The tasks whose interval has passed since they last ran.

        Args:
            now: The time; the clock without it.

        Returns:
            Their names.
        """
        now = time.time() if now is None else now
        cache = caches[self.cache]
        return [name for name, every in self.tasks if now - cache.get(self.key(name), 0) >= every]

    def run_due(self, now: float | None = None) -> list[str]:
        """Run the tasks that are due, and remember when.

        A task that fails is logged and runs again at the next call; the others run still.

        Args:
            now: The time; the clock without it.

        Returns:
            The names of those that ran without an error.
        """
        now = time.time() if now is None else now
        cache = caches[self.cache]
        tasks = waf_tasks()
        ran = []
        for name in self.due(now):
            try:
                getattr(tasks, name)()
            except Exception:
                logger.exception("django_slow_bot_visitors: the task %s of django-waf failed", name)
                continue
            cache.set(self.key(name), now, timeout=None)
            ran.append(name)
        return ran
