# django-slow-bot-visitors

Less traffic of bots for Django sites, shared by the sites of PyCalendar
(dashboard.pycal.org and insight.pycal.org). It builds on
[django-waf](https://github.com/icvoss/django-waf), which it pins, and adds what django-waf does
not do: limits for visitors who are not signed in, also for crawlers spread over many addresses,
the robots.txt of the site, and no JavaScript challenge for the addresses of programs. Each site
configures it with the setting `SLOW_BOT_VISITORS` and pins a version (a tag of this repository).

What protects a site:

- **django-waf** (`django_slow_bot_visitors.waf_middleware.WafMiddleware`): rules for addresses,
  networks and agents, scores of suspicious requests, the detection of crawlers in the
  background, and a challenge in JavaScript for pages that people see. The middleware of this
  package replaces that of django-waf: it never challenges `CHALLENGE_EXEMPT_PATHS` (JSON,
  text, `/api/`), which programs read and cannot solve; the rules below limit them. Blocks stay.
- **`CrawlerGuard`** (middleware): an agent of a crawler on a path that the site's own
  robots.txt forbids it gets 403. django-waf's classification of agents finds the crawlers,
  `CRAWLER_AGENTS` adds more; link previews of chats (`LINK_PREVIEW_AGENTS`) pass. The patterns
  `*` and `$` of robots.txt count, as for the crawlers of Google and Bing.
- **`VisitorGuard`** (middleware): rules count the requests of visitors who are not signed in,
  per address or together (`shared`, which keeps no address: a crawler on many addresses). Over
  a rule: 429 with `Retry-After`, before the view runs. Every rule that matches counts, so a
  program that goes on stays refused.
- **`ActionLimit`**: how often an address may do an action inside a view, such as adding a
  repository; raises `LimitReached`.
- **The page of the challenge** replaces django-waf's: translated (English, German, Spanish),
  its script a static file (no inline JavaScript, for a strict Content-Security-Policy), and a
  link to sign in for browsers without JavaScript. `django_slow_bot_visitors` comes before
  `django_waf` in `INSTALLED_APPS` for it (`manage.py check` says so).
- **`Schedule`** (`manage.py django_slow_bot_visitors_tasks`): the regular tasks of django-waf
  (detection, expiry, pruning of the logs), without Celery.

Signed-in people, the paths of `EXEMPT_PATHS` and private addresses (for rules per address) are
never counted. Counts live in Redis, in windows of the rate; addresses are kept as hashes.

## Install

```sh
uv add django-slow-bot-visitors
```

From [PyPI](https://pypi.org/project/django-slow-bot-visitors/). After the tests of a tag `v1.2.3`
pass, the workflow `tests` puts it on PyPI (trusted publishing, the environment `PyPI`), then
makes its release on GitHub with the same wheel and source. Not from git: this repository uses
SHA-256, which uv cannot fetch.

```python
INSTALLED_APPS = [
    ...,
    "django_slow_bot_visitors",
    "django_waf",
]  # this one first: its challenge page
MIDDLEWARE = [
    ...,
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django_slow_bot_visitors.waf_middleware.WafMiddleware",  # in place of django-waf's, after auth
    "django_slow_bot_visitors.crawler_guard.CrawlerGuard",
    "django_slow_bot_visitors.visitor_guard.VisitorGuard",
    ...,
]
CACHES = {
    "default": {"BACKEND": "django_redis.cache.RedisCache", "LOCATION": "redis://redis:6379/0"}
}
DJANGO_WAF_TRUSTED_PROXIES = ["127.0.0.0/8"]  # nginx of the container; Caddy, ... too
DJANGO_WAF_FEED_ENABLED = False  # no list of addresses from other sites
DJANGO_WAF_BLOCK_RESPONSE_HANDLER = "django_slow_bot_visitors.waf_handlers.blocked"
DJANGO_WAF_THROTTLE_RESPONSE_HANDLER = "django_slow_bot_visitors.waf_handlers.throttled"
SLOW_BOT_VISITORS = {
    "EXEMPT_PATHS": [r"^/static/", r"^/accounts/", r"^/admin/", r"^/health/"],
    "RULES": [
        {"name": "pages-minute", "rate": "60/m"},
        {"name": "pages-hour", "rate": "600/h"},
        {"name": "downloads", "rate": "10/h", "paths": [r"\.csv$"]},
        # all visitors together: a crawler on many addresses that chooses columns
        {"name": "columns", "rate": "5/5s", "key": "shared", "params": ["col"]},
    ],
    "ROBOTS": "mysite.robots.text",  # or the path of the file robots.txt
}
```

and `path("waf/", include("django_waf.urls"))` for the challenge. Run
`manage.py django_slow_bot_visitors_tasks` every few minutes (cron, or the site's worker calls
`Schedule().run_due()`). `manage.py check` checks the setting and the order of the middlewares;
django-waf checks its own.

## The setting SLOW_BOT_VISITORS

| Key | Default | What |
| --- | --- | --- |
| `ENABLED` | `True` | False turns the guards and the action limits off |
| `PRIVATE_NETWORKS` | 10/8, 172.16/12, 192.168/16, 127/8, 169.254/16, ::1, fc00::/7, fe80::/10 | never limited per address |
| `EXEMPT_PATHS` | static, favicon, robots.txt | patterns of paths no rule counts; add the sign in |
| `CHALLENGE_EXEMPT_PATHS` | `\.json$`, `\.txt$`, `\.xml$`, `\.ics$`, `^/api/` | patterns of paths django-waf never challenges with JavaScript |
| `SIGNED_IN_PASS` | `True` | people who are signed in pass django-waf too, not only its staff |
| `RULES` | none | each: `name`, `rate` (`60/m`, `5/5s`, `1000/h`), `key` (`address` or `shared`), `paths` (patterns), `params` (query parameters, one of which counts), `methods` (GET, HEAD) |
| `CRAWLER_AGENTS` | `bot\|crawl\|spider\|...` | pattern of more crawlers, case ignored |
| `LINK_PREVIEW_AGENTS` | Slack, Discord, Mastodon, Bluesky, ... | crawlers that always pass |
| `ROBOTS` | none | the site's robots.txt: a function's dotted path or a file; none: no crawler guard |
| `SIGN_IN_URL` | `/accounts/login/` | linked from the page of a refusal, with `next=` |
| `TEMPLATE` | `django_slow_bot_visitors/refused.html` | the page of a refusal: `refusal`, `sign_in_url` |
| `RESPOND` | none | dotted path of `respond(request, refusal)`: the site's own answer, such as its errors |
| `CACHE` | `default` | the cache that counts; Redis, shared by the processes of the site |
| `KEY_PREFIX` | `slow-bot-visitors` | start of the keys in the cache |
| `LOAD_SLOW_PER_MINUTE` | `0` | so many slow answers in a minute put the site under heavy load; `0` never |
| `LOAD_SLOW_SECONDS` | `5` | an answer that takes so long is slow |
| `LOAD_HOLD_SECONDS` | `600` | how long the heavy load lasts after |

Under heavy load, every visitor who is not signed in solves the puzzle of django-waf first, on
the pages for people (GET and HEAD, not the `CHALLENGE_EXEMPT_PATHS` and `EXEMPT_PATHS`); the
puzzle says that the site is under heavy load. Who solved it has the cookie of django-waf for
their address and goes on, as long as the rules and the crawler guard let them. Crawlers that
use a new address for every request pass every limit per address, but not the puzzle. The
answers are measured by `WafMiddleware` and counted in the `CACHE`, which all processes share.

The address of a visitor is django-waf's (`DJANGO_WAF_TRUSTED_PROXIES`). A `Refusal` has `kind`
(`crawler`, `limit`, `action`, `blocked`), `name`, `retry_after`, `address` (the counted
address, "" for shared rules), `rate` and `status` (403 or 429).

## The tests: also those of django-waf

```sh
python -m django_slow_bot_visitors.testsuite   # needs django-slow-bot-visitors[test]
```

runs three suites at the same time, each in its own process, those of django-waf with
pytest-xdist (`SLOW_BOT_VISITORS_TEST_WORKERS` processes each, half of the processors by
default):

1. the tests of this package (with django-waf, Redis faked by fakeredis);
2. the tests of django-waf of the pinned version (`waf/tests`, copied unchanged, MIT);
3. the tests of django-waf with this package as a site uses it: its middleware in place of
   django-waf's, its app (and its page of the challenge) before `django_waf`.

The tests ship in the wheel, so that a site runs them from its own tests, offline, with its own
versions of the packages. After the pin of django-waf changes, `make waf-tests` copies its tests
again; the suite fails while they are of another version.

## The real address behind proxies (nginx)

Behind a proxy, nginx sees the proxy. Let nginx take the visitor from `X-Forwarded-For` and log
both:

```nginx
set_real_ip_from 10.0.0.0/8;
set_real_ip_from 172.16.0.0/12;
set_real_ip_from 192.168.0.0/16;
set_real_ip_from 127.0.0.0/8;
set_real_ip_from fc00::/7;
set_real_ip_from ::1;
real_ip_header X-Forwarded-For;
real_ip_recursive on;
log_format visitors '$remote_addr (via $realip_remote_addr) "$request" $status '
                    '$request_time "$http_user_agent" "$http_x_forwarded_for"';
access_log /dev/stdout visitors;
```

and pass on `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`.

## Development

```sh
make dev          # the packages and the hooks of pre-commit
make test         # all three suites
make lint
make messages     # compile the translations (de, es)
make waf-tests    # copy the tests of the pinned django-waf
```

License: AGPL-3.0-or-later. `waf/tests` and `waf/LICENSE`: MIT, of django-waf.
