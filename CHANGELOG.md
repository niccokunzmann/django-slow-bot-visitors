# Changelog

## 0.5.1 (2026-12-20)

- The heavy load starts as soon as a minute has `LOAD_SLOW_PER_MINUTE` slow answers, not at
  the next look at it, which could be in the next minute, which starts at 0 again.

## 0.5.0 (2026-12-20)

- Heavy load: when a minute has `LOAD_SLOW_PER_MINUTE` answers that took `LOAD_SLOW_SECONDS`
  or longer, every visitor who is not signed in solves the puzzle of django-waf first, for
  `LOAD_HOLD_SECONDS`; the puzzle says that the site is under heavy load. Who solved it goes on
  with the cookie of django-waf. Off by default. Against crawlers that use a new address for
  every request, which no limit per address stops.

## 0.4.1 (2026-12-14)

- The first release on PyPI: the workflow `tests` publishes a tag there after its tests pass,
  then makes its release on GitHub. 0.4.0 has no release: PyPI expected the workflow `tests`.

## 0.4.0 (2026-12-14)

- The package of Python is `django_slow_bot_visitors`, as the repository and the distribution
  are named, instead of `slow_bot_visitors`. Sites change their imports, `INSTALLED_APPS`
  (`"django_slow_bot_visitors"`), `MIDDLEWARE` and their handlers of django-waf to the new name;
  `{% load django_slow_bot_visitors %}`, the command `manage.py django_slow_bot_visitors_tasks`,
  the checks `django_slow_bot_visitors.E001`, ... and the tests
  `python -m django_slow_bot_visitors.testsuite` are renamed with it. The setting
  `SLOW_BOT_VISITORS` and the keys in Redis stay.

## 0.3.0 (2026-12-13)

- People who are signed in pass django-waf too, as they pass the guards (`SIGNED_IN_PASS`, on by
  default): django-waf itself lets only its staff pass, so its burst limit and its challenge
  reached people who are signed in. The middleware comes after the `AuthenticationMiddleware`
  for it (check E004).

## 0.2.2 (2026-12-13)

- The page of the challenge says that it needs JavaScript until its script starts, instead of in
  `<noscript>`, which browsers with scripts turned off by some settings do not show.

## 0.2.1 (2026-12-13)

- `python -m slow_bot_visitors.testsuite` runs inside the virtual environment of a site too:
  pytest-django no longer finds the `manage.py` of the site, whose package `tests` hid those of
  the suites. CI runs the wheel in such a site.

## 0.2.0 (2026-12-13)

- The page of the challenge of django-waf is replaced: translated (de, es), its script a static
  file instead of inline JavaScript, and a link to sign in for browsers without JavaScript. The
  check `slow_bot_visitors.E005` asks for `slow_bot_visitors` before `django_waf`.
- The tests of django-waf run with this app and its page too.
- The translations of templates are tested with texts of many lines.

## 0.1.2 (2026-12-13)

- The tests of django-waf run without Celery too, with its stand-in, as sites run: Celery is no
  longer in the extra `test`, so a site that runs the tests keeps the memory it has live. The
  tests of the schedule of Celery Beat are skipped then; CI runs everything with Celery as well.

## 0.1.1 (2026-12-13)

- Celery is no longer a dependency: it costs about 8 MB in every process of a site, as
  django-waf imports it whenever it is installed. The `Schedule` runs the tasks of django-waf as
  plain functions without it (`slow_bot_visitors.task_functions`). The extra `test` installs
  Celery for the tests of django-waf.

## 0.1.0 (2026-12-13)

- The first release: django-waf with a middleware that never challenges the addresses of
  programs, the crawler guard of robots.txt, limits of visitors, action limits, the tasks of
  django-waf without a worker of Celery, and the tests of django-waf of the pinned version.
