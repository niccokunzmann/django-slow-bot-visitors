"""CrawlerGuard: crawlers may not crawl what robots.txt forbids them."""

import pytest
from django.contrib.auth.models import User

from tests.conftest import visit

pytestmark = pytest.mark.django_db
CRAWLER = "Mozilla/5.0 (compatible; ExampleBot/2.1; +https://example.org/bot)"


@pytest.mark.parametrize(
    ("path", "status"),
    [("/s/x/", 403), ("/s/badges/a.svg", 200), ("/p/?step=2", 403), ("/p/", 200), ("/", 200)],
)
def test_a_crawler_follows_robots_txt(client, path, status):
    assert visit(client, path, agent=CRAWLER).status_code == status


def test_a_refused_crawler_is_told_why(client):
    refused = visit(client, "/s/x/", agent=CRAWLER)
    assert "Not for crawlers" in refused.content.decode()
    assert refused["Cache-Control"] == "no-store" and not refused.has_header("Retry-After")


def test_a_group_for_the_agent_goes_before_the_star(client):
    assert visit(client, "/s/x/", agent="GoodBot/1.0").status_code == 200


@pytest.mark.parametrize(
    "agent", ["Slackbot-LinkExpanding 1.0", "Discordbot/2.0", "Bluesky Cardyb/1.1"]
)
def test_link_previews_pass(client, agent):
    assert visit(client, "/s/x/", agent=agent).status_code == 200


def test_browsers_and_signed_in_people_pass(client):
    assert visit(client, "/s/x/").status_code == 200
    client.force_login(User.objects.create(username="bob"))
    assert visit(client, "/s/x/", agent=CRAWLER).status_code == 200


def test_without_robots_there_is_no_crawler_guard(client, settings):
    settings.SLOW_BOT_VISITORS = {
        k: v for k, v in settings.SLOW_BOT_VISITORS.items() if k != "ROBOTS"
    }
    assert visit(client, "/s/x/", agent=CRAWLER).status_code == 200


def test_robots_txt_as_a_file(client, settings):
    settings.SLOW_BOT_VISITORS = {**settings.SLOW_BOT_VISITORS, "ROBOTS": str(settings.ROBOTS_FILE)}
    assert visit(client, "/s/x/", agent=CRAWLER).status_code == 403
