"""Limits of actions inside views, such as adding a repository, per address."""

from __future__ import annotations

from typing import TYPE_CHECKING

from .address import ClientAddress
from .config import Config
from .counter import WindowCounter
from .errors import LimitReached
from .rate import Rate
from .refusal import ACTION, Refusal

if TYPE_CHECKING:
    from django.http import HttpRequest


class ActionLimit:
    """How often each address of visitors who are not signed in may do an action.

    Private addresses and signed-in people are not limited.

    Args:
        action: The name of the action, such as ``submit``.
        rate: Such as ``10/h``; "" or a rate of 0 for no limit.
    """

    def __init__(self, action: str, rate: str) -> None:
        """Limit an action.

        Args:
            action: The name of the action, such as ``submit``.
            rate: Such as ``10/h``; "" or a rate of 0 for no limit.
        """
        self.action = action
        self.rate = Rate.parse(rate) if rate else None

    def applies(self, request: HttpRequest, address: str) -> bool:
        """Whether the limit counts a request.

        Args:
            request: The request.
            address: The address of the visitor.

        Returns:
            False without a limit, for signed-in people and for private addresses.
        """
        if self.rate is None or self.rate.count <= 0 or not Config.current().enabled:
            return False
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            return False
        return not self.addresses().is_private(address)

    def reached(self, request: HttpRequest) -> bool:
        """Whether the visitor may not do the action again now, without counting it.

        Args:
            request: The request.

        Returns:
            True if the limit is reached.
        """
        address = self.addresses().of(request)
        if not self.applies(request, address):
            return False
        return bool(self.counter().reached(self.name, address, self.rate))

    def count(self, request: HttpRequest) -> None:
        """Count the action of a visitor.

        Args:
            request: The request of the action.

        Raises:
            LimitReached: The address did it too often in this window.
        """
        address = self.addresses().of(request)
        if not self.applies(request, address):
            return
        wait = self.counter().hit(self.name, address, self.rate)
        if wait:
            raise LimitReached(
                Refusal(
                    ACTION,
                    name=self.action,
                    retry_after=wait,
                    address=address,
                    rate=f"{self.rate.count}/{self.rate.seconds}s",
                )
            )

    @property
    def name(self) -> str:
        """The name of the count in the cache, apart from the rules."""
        return f"action:{self.action}"

    @staticmethod
    def addresses() -> ClientAddress:
        """The addresses as the configuration trusts them."""
        config = Config.current()
        return ClientAddress(config.private_networks)

    @staticmethod
    def counter() -> WindowCounter:
        """The counter in the cache of the configuration."""
        config = Config.current()
        return WindowCounter(config.cache, config.key_prefix)
