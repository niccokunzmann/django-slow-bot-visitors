"""The errors of the package."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .refusal import Refusal


class LimitReached(Exception):
    """A visitor did an action more often than its limit allows (``ActionLimit``).

    Attributes:
        refusal: The action, its rate, the counted address and the seconds to wait.
    """

    def __init__(self, refusal: Refusal) -> None:
        """The limit of an action is reached.

        Args:
            refusal: The action, its rate, the counted address and the seconds to wait.
        """
        super().__init__(f"{refusal.name}: more than {refusal.rate} from {refusal.address}")
        self.refusal = refusal
