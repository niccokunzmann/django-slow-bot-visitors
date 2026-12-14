"""ActionLimit: how often an address may do an action inside a view."""

import pytest
from django.contrib.auth.models import AnonymousUser, User
from django.test import RequestFactory

from django_slow_bot_visitors.action_limit import ActionLimit
from django_slow_bot_visitors.errors import LimitReached

pytestmark = pytest.mark.django_db


def request(address="203.0.113.9", user=None):
    found = RequestFactory().post("/", HTTP_X_FORWARDED_FOR=address, REMOTE_ADDR="127.0.0.1")
    found.user = user or AnonymousUser()
    return found


def test_an_address_does_an_action_only_so_often():
    limit = ActionLimit("submit", "2/h")
    limit.count(request())
    assert not limit.reached(request())
    limit.count(request())
    assert limit.reached(request())
    with pytest.raises(LimitReached) as raised:
        limit.count(request())
    refusal = raised.value.refusal
    assert (refusal.kind, refusal.name, refusal.address, refusal.status) == (
        "action",
        "submit",
        "203.0.113.9",
        429,
    )
    assert refusal.retry_after > 60
    limit.count(request("198.51.100.7"))  # another address


def test_signed_in_people_private_addresses_and_no_rate_are_not_limited():
    bob = User.objects.create(username="bob")
    for _ in range(3):
        ActionLimit("fetch", "1/h").count(request(user=bob))
        ActionLimit("fetch", "1/h").count(request("10.0.0.5"))
        ActionLimit("fetch", "").count(request())
        ActionLimit("fetch", "0/h").count(request())


def test_actions_and_rules_count_apart():
    ActionLimit("pages-minute", "1/h").count(request())
    assert not ActionLimit("other", "1/h").reached(request())
