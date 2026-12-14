"""Less traffic of bots for Django sites, shared by the sites of PyCalendar.

Two middlewares protect a site, configured by the setting ``SLOW_BOT_VISITORS`` (:class:`Config`):

- :class:`~django_slow_bot_visitors.crawler_guard.CrawlerGuard` refuses crawlers on the paths
  that the site's own robots.txt forbids them.
- :class:`~django_slow_bot_visitors.visitor_guard.VisitorGuard` limits the requests of visitors
  who are not signed in, by rules: per address, or together for one kind of expensive request.

:class:`~django_slow_bot_visitors.action_limit.ActionLimit` limits actions, such as adding a
repository, inside a view.
"""

from importlib.metadata import version

__version__ = version("django-slow-bot-visitors")
