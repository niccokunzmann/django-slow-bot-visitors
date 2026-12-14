"""``manage.py django_slow_bot_visitors_tasks``: run the regular work of django-waf that is due."""

from django.core.management.base import BaseCommand

from django_slow_bot_visitors.config import Config
from django_slow_bot_visitors.schedule import Schedule


class Command(BaseCommand):
    """Run the commands of django-waf whose interval has passed (``Schedule``)."""

    help = "Run the regular work of django-waf that is due, such as detecting crawlers."

    def handle(self, *args: object, **options: object) -> None:
        """Run what is due and say what ran.

        Args:
            *args: Not used.
            **options: Of Django.
        """
        ran = Schedule(cache=Config.current().cache).run_due()
        self.stdout.write(", ".join(ran) if ran else "nothing due")
