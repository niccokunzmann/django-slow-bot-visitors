"""The address of a visitor behind the trusted proxies, and whether it is private."""

from __future__ import annotations

import ipaddress
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from django.http import HttpRequest

# the networks of one's own machines: never limited, so that a proxy that hides the visitors
# does not put all of them under one limit
# (an explicit list, not ``is_private``: documentation addresses such as 203.0.113.9 count)
PRIVATE = (
    "10.0.0.0/8",
    "172.16.0.0/12",
    "192.168.0.0/16",
    "127.0.0.0/8",
    "169.254.0.0/16",
    "::1/128",
    "fc00::/7",
    "fe80::/10",
)


class ClientAddress:
    """Finds the address of the visitor of a request, and whether it is private.

    The address is that of django-waf (``resolve_client_ip``): behind proxies of
    ``DJANGO_WAF_TRUSTED_PROXIES`` (ranges, such as ``172.16.0.0/12``), ``X-Forwarded-For`` is read
    from the right, skipping the trusted proxies. So both packages count the same address.

    Args:
        private: The networks whose addresses are never limited.
    """

    def __init__(self, private: tuple[str, ...] = PRIVATE) -> None:
        """Find addresses.

        Args:
            private: The networks whose addresses are never limited.
        """
        self.private = tuple(ipaddress.ip_network(network) for network in private)

    @staticmethod
    def of(request: HttpRequest) -> str:
        """The address of the visitor.

        Args:
            request: The request.

        Returns:
            The address; "" if the request has none.
        """
        from django_waf.services.client_ip import resolve_client_ip

        return resolve_client_ip(request)

    def is_private(self, address: str) -> bool:
        """Whether an address is in one of the private networks.

        Args:
            address: The address.

        Returns:
            True for a private address; also for an address that is none, such as "".

        Examples:
            >>> ClientAddress().is_private("10.1.2.3"), ClientAddress().is_private("8.8.8.8")
            (True, False)
        """
        try:
            found = ipaddress.ip_address(address)
        except ValueError:
            return True  # no address: nothing to count it by
        return any(found in network for network in self.private)
