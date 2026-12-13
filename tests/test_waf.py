"""django-waf with the middleware, handlers, schedule and checks of this package."""

import pytest
from django.core.management import call_command
from django_waf.enums import RuleAction, RuleType
from django_waf.testing.factories import BlockRuleFactory

from slow_bot_visitors.config import Config
from slow_bot_visitors.schedule import TASKS, Schedule

from .conftest import visit

pytestmark = pytest.mark.django_db

ADDRESS = "198.51.100.7"


def rule(action):
    BlockRuleFactory(rule_type=RuleType.IP, pattern=ADDRESS, action=action)


def test_a_page_for_people_is_challenged_with_javascript(client):
    rule(RuleAction.CHALLENGE)
    response = visit(client, "/projects/", address=ADDRESS)
    assert response.status_code == 302
    assert "/waf/challenge/" in response["Location"]


@pytest.mark.parametrize("path", ["/projects/x.json", "/llms.txt", "/api/projects/"])
def test_an_address_for_programs_is_never_challenged(client, path):
    rule(RuleAction.CHALLENGE)
    response = visit(client, path, address=ADDRESS)
    assert response.status_code == 200


def test_other_visitors_are_not_challenged(client):
    rule(RuleAction.CHALLENGE)
    assert visit(client, "/projects/").status_code == 200


def test_a_blocked_address_is_blocked_on_json_too(client):
    rule(RuleAction.BLOCK)
    response = visit(client, "/projects/x.json", address=ADDRESS)
    assert response.status_code == 403
    assert response["Cache-Control"] == "no-store"


def test_a_block_shows_the_page_of_this_package(client):
    rule(RuleAction.BLOCK)
    response = visit(client, "/projects/", address=ADDRESS)
    assert response.status_code == 403
    assert b"Access denied" in response.content


def test_the_paths_for_programs_can_be_configured(settings):
    settings.SLOW_BOT_VISITORS = {"CHALLENGE_EXEMPT_PATHS": [r"^/feed/"]}
    assert Config.current().no_challenge("/feed/all")
    assert not Config.current().no_challenge("/projects/x.json")


def test_every_task_is_one_of_django_waf():
    import django_waf.tasks

    for name, _ in TASKS:
        assert callable(getattr(django_waf.tasks, name))


def test_the_schedule_runs_every_task_once_until_it_is_due_again():
    schedule = Schedule()
    assert schedule.run_due(now=1_000_000) == [name for name, _ in TASKS]
    assert schedule.run_due(now=1_000_001) == []
    assert schedule.run_due(now=1_000_000 + 5 * 60) == ["flush_rule_hit_counts"]


def test_a_failing_task_runs_again_and_the_others_run(monkeypatch):
    import django_waf.tasks

    def fail():
        raise RuntimeError("Redis is gone")

    monkeypatch.setattr(django_waf.tasks, "detect_anomalies", fail)
    ran = Schedule().run_due(now=1_000_000)
    assert "detect_anomalies" not in ran
    assert "expire_rules" in ran
    assert Schedule().due(now=1_000_001) == ["detect_anomalies"]


def test_the_command_runs_what_is_due(capsys):
    call_command("slow_bot_visitors_tasks")
    assert "detect_anomalies" in capsys.readouterr().out
    call_command("slow_bot_visitors_tasks")
    assert "nothing due" in capsys.readouterr().out


def test_the_tasks_run_without_celery():
    """A site without Celery: the tasks of django-waf are plain functions (no 8 MB per process)."""
    import subprocess
    import sys

    script = """
import sys
class NoCelery:
    def find_spec(self, name, path=None, target=None):
        if name == "celery" or name.startswith("celery."):
            raise ImportError("no celery")
sys.meta_path.insert(0, NoCelery())
import django
django.setup()
from django.core.management import call_command
call_command("migrate", verbosity=0)
from slow_bot_visitors.schedule import TASKS, Schedule
assert Schedule().run_due(now=1_000_000) == [name for name, _ in TASKS], "not every task ran"
assert not hasattr(sys.modules["celery"], "Celery"), "the real Celery"
print("ok")
"""
    from django.conf import settings

    environment = {
        "DJANGO_SETTINGS_MODULE": settings.SETTINGS_MODULE,
        "PYTHONPATH": ":".join(sys.path),
    }
    result = subprocess.run(  # noqa: S603, this Python
        [sys.executable, "-c", script], capture_output=True, text=True, env=environment, check=False
    )
    assert result.stdout.strip().endswith("ok"), result.stderr[-3000:]
