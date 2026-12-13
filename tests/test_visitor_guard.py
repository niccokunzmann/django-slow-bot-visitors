"""VisitorGuard: the rules for visitors who are not signed in."""

import pytest
from django.contrib.auth.models import User

from tests.conftest import visit

pytestmark = pytest.mark.django_db


def test_a_visitor_over_a_rule_gets_429(client):
    assert [visit(client, "/p/").status_code for _ in range(3)] == [200, 200, 200]
    refused = visit(client, "/p/")
    assert refused.status_code == 429
    assert 1 <= int(refused["Retry-After"]) <= 60
    assert refused["Cache-Control"] == "no-store"
    page = refused.content.decode()
    assert "Too many requests" in page and "203.0.113.9" in page  # the counted address
    assert 'href="/accounts/login/?next=%2Fp%2F"' in page


def test_each_address_has_its_own_count(client):
    for _ in range(4):
        visit(client, "/p/")
    assert visit(client, "/p/", address="198.51.100.7").status_code == 200


def test_signed_in_people_are_not_counted(client):
    client.force_login(User.objects.create(username="bob"))
    assert {visit(client, "/p/").status_code for _ in range(6)} == {200}


def test_exempt_paths_are_not_counted(client):
    for _ in range(5):
        assert visit(client, "/accounts/login/").status_code == 200
    assert visit(client, "/p/").status_code == 200  # a refused visitor can still sign in


@pytest.mark.parametrize(
    "address", ["10.1.2.3", "172.20.0.5", "192.168.1.1", "127.0.0.1", "fe80::1"]
)
def test_private_addresses_are_never_counted_per_address(client, address):
    assert {visit(client, "/p/", address=address).status_code for _ in range(6)} == {200}


def test_every_rule_that_matches_counts(client):
    assert visit(client, "/data.csv").status_code == 200
    refused = visit(client, "/data.csv")
    assert refused.status_code == 429 and int(refused["Retry-After"]) > 60  # downloads: an hour
    visit(client, "/p/")
    assert visit(client, "/p/").status_code == 429  # the refused downloads counted as pages


def test_a_shared_rule_counts_all_visitors_together_and_keeps_no_address(client):
    assert visit(client, "/t/?col=a", address="203.0.113.1").status_code == 200
    assert visit(client, "/t/?col=b", address="203.0.113.2").status_code == 200
    refused = visit(client, "/t/?col=c", address="203.0.113.3")
    assert refused.status_code == 429
    assert "203.0.113.3" not in refused.content.decode()
    assert visit(client, "/t/", address="203.0.113.4").status_code == 200  # without col


def test_posts_are_not_counted_by_default(client):
    for _ in range(5):
        client.post("/p/", HTTP_X_FORWARDED_FOR="203.0.113.9", REMOTE_ADDR="127.0.0.1")
    assert visit(client, "/p/").status_code == 200


def test_the_guard_can_be_turned_off(client, settings):
    settings.SLOW_BOT_VISITORS = {**settings.SLOW_BOT_VISITORS, "ENABLED": False}
    assert {visit(client, "/p/").status_code for _ in range(6)} == {200}


def test_a_site_answers_with_its_own_errors(client, settings):
    settings.SLOW_BOT_VISITORS = {
        **settings.SLOW_BOT_VISITORS,
        "RESPOND": "tests.responses.respond",
    }
    for _ in range(3):
        visit(client, "/p/")
    refused = visit(client, "/p/")
    assert refused.status_code == 429 and refused.content == b"own: limit pages-minute"
    assert refused["Retry-After"] and refused["Cache-Control"] == "no-store"


def test_the_page_is_translated(client):
    for _ in range(3):
        visit(client, "/p/")
    refused = visit(client, "/p/", HTTP_ACCEPT_LANGUAGE="de")
    assert "Zu viele Anfragen" in refused.content.decode()
