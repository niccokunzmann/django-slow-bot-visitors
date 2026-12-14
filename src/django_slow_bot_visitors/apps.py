"""The Django app: its checks of the setting ``SLOW_BOT_VISITORS``."""

from django.apps import AppConfig


class SlowBotVisitorsConfig(AppConfig):
    """The app ``django_slow_bot_visitors``: its templates, translations and checks."""

    name = "django_slow_bot_visitors"
    verbose_name = "Slow bot visitors"

    def ready(self) -> None:
        """Register the checks of the configuration."""
        from . import checks  # noqa: F401, the checks register themselves
