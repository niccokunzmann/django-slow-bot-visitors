# The tests of django-waf

`tests/` and `LICENSE` are copied unchanged from [django-waf](https://github.com/icvoss/django-waf)
at the tag of `VERSION`, the version this package pins (MIT license, see `LICENSE`). Do not edit
them: `make waf-tests` copies them again after the pin changes.

`python -m django_slow_bot_visitors.testsuite` runs them twice: with the settings of django-waf, and
with `django_slow_bot_visitors_settings.py`, which puts the middleware of this package in place of that
of django-waf.
