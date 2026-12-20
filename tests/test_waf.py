"""django-waf with the middleware, handlers, schedule and checks of this package."""

import hashlib
import itertools
import json
import re

import pytest
from django.core.management import call_command
from django_waf.enums import RuleAction, RuleType
from django_waf.testing.factories import BlockRuleFactory

from django_slow_bot_visitors.config import Config
from django_slow_bot_visitors.schedule import TASKS, Schedule
from django_slow_bot_visitors.task_functions import waf_tasks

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
    tasks = waf_tasks()
    for name, _ in TASKS:
        assert callable(getattr(tasks, name))


def test_the_schedule_runs_every_task_once_until_it_is_due_again():
    schedule = Schedule()
    assert schedule.run_due(now=1_000_000) == [name for name, _ in TASKS]
    assert schedule.run_due(now=1_000_001) == []
    assert schedule.run_due(now=1_000_000 + 5 * 60) == ["flush_rule_hit_counts"]


def test_a_failing_task_runs_again_and_the_others_run(monkeypatch):
    def fail():
        raise RuntimeError("Redis is gone")

    monkeypatch.setattr(waf_tasks(), "detect_anomalies", fail)
    ran = Schedule().run_due(now=1_000_000)
    assert "detect_anomalies" not in ran
    assert "expire_rules" in ran
    assert Schedule().due(now=1_000_001) == ["detect_anomalies"]


def test_the_command_runs_what_is_due(capsys):
    call_command("django_slow_bot_visitors_tasks")
    assert "detect_anomalies" in capsys.readouterr().out
    call_command("django_slow_bot_visitors_tasks")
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
from django_slow_bot_visitors.schedule import TASKS, Schedule
from django_slow_bot_visitors.task_functions import waf_tasks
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


def challenge_page(client, language="en"):
    rule(RuleAction.CHALLENGE)
    location = visit(client, "/projects/", address=ADDRESS)["Location"]
    return location, visit(client, location, address=ADDRESS, HTTP_ACCEPT_LANGUAGE=language)


def test_the_challenge_is_the_page_of_this_package_in_the_language_of_the_visitor(client):
    _, page = challenge_page(client, "de")
    content = page.content.decode()
    assert page.status_code == 200
    assert '<html lang="de">' in content
    assert "Einen Moment, bitte" in content
    assert "Das Rätsel braucht JavaScript" in content  # until the script starts
    assert "/accounts/login/?next=%2Fprojects%2F" in content


def test_the_challenge_has_no_inline_javascript(client):
    _, page = challenge_page(client)
    content = page.content.decode()
    scripts = re.findall(r"<script[^>]*>(.*?)</script>", content, flags=re.S)
    assert scripts == [""]
    assert 'src="/static/django_slow_bot_visitors/challenge.js"' in content


def test_the_answer_of_the_script_lets_the_visitor_through(client):
    """What static/django_slow_bot_visitors/challenge.js sends, as django-waf expects it."""
    _, page = challenge_page(client)
    content = page.content.decode()
    data = dict(re.findall(r'data-(token|difficulty|next|post)="([^"]*)"', content))
    difficulty = int(data["difficulty"])
    nonce = next(
        n
        for n in itertools.count()
        if int.from_bytes(hashlib.sha256(f"{data['token']}{n}".encode()).digest())
        >> (256 - difficulty)
        == 0
    )
    response = client.post(
        data["post"],
        json.dumps({"token": data["token"], "nonce": str(nonce), "next": data["next"]}),
        content_type="application/json",
        HTTP_X_FORWARDED_FOR=ADDRESS,
        REMOTE_ADDR="127.0.0.1",
        HTTP_USER_AGENT="Mozilla/5.0",
    )
    assert response.status_code in (200, 302)
    assert "waf_pass" in response.cookies
    assert visit(client, data["next"], address=ADDRESS).status_code == 200


def test_the_script_sends_what_the_test_sends():
    from pathlib import Path

    import django_slow_bot_visitors

    script = (
        Path(django_slow_bot_visitors.__file__).parent
        / "static/django_slow_bot_visitors/challenge.js"
    )
    script = script.read_text()
    assert "JSON.stringify({ token: token, nonce: solution, next: page.dataset.next })" in script
    assert "sha256(token + nonce.toString())" in script


def test_the_checks_find_this_app_after_django_waf(settings):
    from django.core.checks import run_checks

    settings.INSTALLED_APPS = [
        app for app in settings.INSTALLED_APPS if app != "django_slow_bot_visitors"
    ] + ["django_slow_bot_visitors"]
    assert "django_slow_bot_visitors.E005" in [e.id for e in run_checks()]


def test_people_who_are_signed_in_pass_django_waf(client, django_user_model):
    rule(RuleAction.CHALLENGE)
    client.force_login(django_user_model.objects.create_user("ada"))
    assert visit(client, "/projects/", address=ADDRESS).status_code == 200


def test_people_who_are_signed_in_can_be_looked_at_by_django_waf(
    client, django_user_model, settings
):
    settings.SLOW_BOT_VISITORS = {**settings.SLOW_BOT_VISITORS, "SIGNED_IN_PASS": False}
    rule(RuleAction.CHALLENGE)
    client.force_login(django_user_model.objects.create_user("ada"))
    assert visit(client, "/projects/", address=ADDRESS).status_code == 302


def test_the_checks_find_the_middleware_of_django_waf_before_the_sign_in(settings):
    from django.core.checks import run_checks

    settings.MIDDLEWARE = [
        "django_slow_bot_visitors.waf_middleware.WafMiddleware",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
    ]
    assert "django_slow_bot_visitors.E004" in [e.id for e in run_checks()]


@pytest.fixture
def heavy(settings):
    """The site is under heavy load: one slow answer in a minute is enough."""
    from django_slow_bot_visitors.load import Load

    settings.SLOW_BOT_VISITORS = {**settings.SLOW_BOT_VISITORS, "LOAD_SLOW_PER_MINUTE": 1}
    Load().record(60)
    return Load()


def test_without_load_nobody_is_held_up(client):
    from django_slow_bot_visitors.load import Load

    assert not Load().heavy(), "LOAD_SLOW_PER_MINUTE is 0 by default"
    assert visit(client, "/projects/").status_code == 200


def test_slow_answers_put_the_site_under_heavy_load(settings):
    from django_slow_bot_visitors.load import Load

    settings.SLOW_BOT_VISITORS = {
        **settings.SLOW_BOT_VISITORS,
        "LOAD_SLOW_PER_MINUTE": 3,
        "LOAD_SLOW_SECONDS": 5,
    }
    load = Load()
    for seconds in (1, 4.9, 5, 6):
        load.record(seconds, now=600)
    assert not load.heavy(now=600), "two slow answers"
    load.record(10, now=600)
    assert load.heavy(now=600)
    assert load.heavy(now=900), "it lasts LOAD_HOLD_SECONDS"


def test_under_heavy_load_every_visitor_solves_the_puzzle_first(client, heavy):
    response = visit(client, "/projects/?page=2")
    assert response.status_code == 302
    assert response["Location"] == "/waf/challenge/?next=/projects/?page=2"
    page = client.get(response["Location"], HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert "under heavy load" in page.content.decode()


@pytest.mark.parametrize("path", ["/projects/x.json", "/robots.txt", "/accounts/login/"])
def test_under_heavy_load_programs_and_the_sign_in_are_not_held_up(client, heavy, path):
    assert visit(client, path).status_code != 302


def test_under_heavy_load_people_who_are_signed_in_pass(client, heavy, django_user_model):
    client.force_login(django_user_model.objects.create(username="ann"))
    assert visit(client, "/projects/").status_code == 200


def test_under_heavy_load_who_solved_the_puzzle_goes_on(client, heavy):
    from django.http import HttpResponse
    from django_waf.services.challenge_service import issue_pass_cookie

    solved = HttpResponse()
    issue_pass_cookie(solved, "token", ADDRESS)
    client.cookies["waf_pass"] = solved.cookies["waf_pass"].value
    assert visit(client, "/projects/", address=ADDRESS).status_code == 200
    assert visit(client, "/projects/", address="203.0.113.10").status_code == 302, (
        "the cookie belongs to its address"
    )


def test_under_heavy_load_forms_are_not_sent_to_the_puzzle(client, heavy):
    response = client.post("/projects/", HTTP_X_FORWARDED_FOR="203.0.113.9")
    assert response.status_code != 302


def test_load_settings_below_0_are_refused():
    with pytest.raises(ValueError, match="LOAD_HOLD_SECONDS"):
        Config.of({"LOAD_HOLD_SECONDS": -1})


def test_heavy_load_lasts_into_the_next_minute(settings):
    from django_slow_bot_visitors.load import Load

    settings.SLOW_BOT_VISITORS = {**settings.SLOW_BOT_VISITORS, "LOAD_SLOW_PER_MINUTE": 2}
    load = Load()
    load.record(10, now=59)
    load.record(10, now=59.9)
    assert load.heavy(now=60), "the new minute has no slow answers yet"
