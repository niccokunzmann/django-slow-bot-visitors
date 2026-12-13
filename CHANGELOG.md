# Changelog

## 0.1.1 (2026-12-13)

- Celery is no longer a dependency: it costs about 8 MB in every process of a site, as
  django-waf imports it whenever it is installed. The `Schedule` runs the tasks of django-waf as
  plain functions without it (`slow_bot_visitors.task_functions`). The extra `test` installs
  Celery for the tests of django-waf.

## 0.1.0 (2026-12-13)

- The first release: django-waf with a middleware that never challenges the addresses of
  programs, the crawler guard of robots.txt, limits of visitors, action limits, the tasks of
  django-waf without a worker of Celery, and the tests of django-waf of the pinned version.
