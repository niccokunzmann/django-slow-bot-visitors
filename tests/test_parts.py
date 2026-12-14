"""The rate, the configuration, the counter, robots.txt and the checks."""

import pytest
from django.core.checks import run_checks

from django_slow_bot_visitors.config import Config
from django_slow_bot_visitors.counter import WindowCounter
from django_slow_bot_visitors.rate import Rate
from django_slow_bot_visitors.robots import RobotsRules


@pytest.mark.parametrize("text", ["", "60", "60/x", "a/m", "-1/m"])
def test_a_rate_that_is_none(text):
    with pytest.raises(ValueError, match="not a rate"):
        Rate.parse(text)


@pytest.mark.parametrize(
    ("setting", "message"),
    [
        ({"RULE": []}, "unknown keys of SLOW_BOT_VISITORS: RULE"),
        ({"RULES": [{"name": "a"}]}, "needs a name and a rate"),
        ({"RULES": [{"name": "a", "rate": "1/m", "key": "ip"}]}, "not one of"),
        ({"RULES": [{"name": "a", "rate": "1/m", "path": "x"}]}, "unknown keys of a rule: path"),
        ({"RULES": [{"name": "a", "rate": "1/m"}, {"name": "a", "rate": "2/m"}]}, "not unique"),
    ],
)
def test_a_wrong_setting_is_an_error(setting, message):
    with pytest.raises(ValueError, match=message):
        Config.of(setting)


def test_the_counter_waits_until_the_next_window():
    counter, rate = WindowCounter(), Rate(2, 60)
    assert counter.hit("r", "a", rate, now=120.0) == 0
    assert counter.hit("r", "a", rate, now=130.0) == 0
    assert counter.hit("r", "a", rate, now=150.0) == 30
    assert counter.reached("r", "a", rate, now=150.0) == 30
    assert counter.hit("r", "a", rate, now=180.0) == 0  # the next window


def test_the_cache_keeps_no_address():
    from django_redis import get_redis_connection

    WindowCounter().hit("r", "203.0.113.9", Rate(1, 60))
    keys = get_redis_connection("default").keys("*")
    assert keys
    assert not [key for key in keys if b"203.0.113.9" in key]


def test_robots_txt_without_groups_allows_all():
    assert RobotsRules.parse("").allows("bot", "/x/")
    assert RobotsRules.parse("User-agent: *\nDisallow:").allows("bot", "/x/")


def test_the_longest_pattern_decides_and_allow_wins_a_tie():
    rules = RobotsRules.parse("User-agent: *\nDisallow: /a\nAllow: /a\nDisallow: /a/b")
    assert rules.allows("bot", "/a/c") and not rules.allows("bot", "/a/b/c")


def test_the_settings_of_the_tests_pass_the_checks():
    assert run_checks() == []


def test_the_checks_find_a_wrong_setting(settings):
    settings.SLOW_BOT_VISITORS = {"RULES": [{"name": "a"}]}
    assert [e.id for e in run_checks()] == ["django_slow_bot_visitors.E001"]
    settings.SLOW_BOT_VISITORS = {"ROBOTS": "/no/such/robots.txt", "RESPOND": "no.such.respond"}
    assert [e.id for e in run_checks()] == [
        "django_slow_bot_visitors.E002",
        "django_slow_bot_visitors.E003",
    ]


def test_the_checks_find_the_guards_before_the_sign_in(settings):
    settings.MIDDLEWARE = [
        "django_slow_bot_visitors.visitor_guard.VisitorGuard",
        "django.contrib.sessions.middleware.SessionMiddleware",
        "django.contrib.auth.middleware.AuthenticationMiddleware",
    ]
    ours = [e.id for e in run_checks() if e.id.startswith("django_slow_bot_visitors.")]
    assert ours == ["django_slow_bot_visitors.E004"]
