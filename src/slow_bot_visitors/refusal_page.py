"""The answer to a refused request: the page of the template, or the site's own answer."""

from __future__ import annotations

from importlib import import_module
from typing import TYPE_CHECKING
from urllib.parse import urlencode

from django.http import HttpResponse
from django.template.loader import render_to_string

if TYPE_CHECKING:
    from django.http import HttpRequest

    from .config import Config
    from .refusal import Refusal


class RefusalPage(HttpResponse):
    """The page of a refusal: 403 or 429 with ``Retry-After``, never kept by caches.

    Args:
        request: The refused request.
        refusal: Why it is refused.
        config: The configuration: its template and its page of signing in.
    """

    def __init__(self, request: HttpRequest, refusal: Refusal, config: Config) -> None:
        """Render the page.

        Args:
            request: The refused request.
            refusal: Why it is refused.
            config: The configuration: its template and its page of signing in.
        """
        context = {"refusal": refusal, "sign_in_url": sign_in_url(request, config)}
        super().__init__(
            render_to_string(config.template, context, request=request), status=refusal.status
        )
        decorate(self, refusal)

    @classmethod
    def answer(cls, request: HttpRequest, refusal: Refusal, config: Config) -> HttpResponse:
        """The answer of the site (``RESPOND``), else the page of the template.

        Args:
            request: The refused request.
            refusal: Why it is refused.
            config: The configuration.

        Returns:
            The answer, with ``Retry-After`` and ``Cache-Control: no-store``.
        """
        if not config.respond:
            return cls(request, refusal, config)
        module, _dot, name = config.respond.rpartition(".")
        response = getattr(import_module(module), name)(request, refusal)
        decorate(response, refusal)
        return response


def sign_in_url(request: HttpRequest, config: Config) -> str:
    """The page of signing in, which leads back to the refused page.

    Args:
        request: The refused request.
        config: The configuration.

    Returns:
        Such as ``/accounts/login/?next=%2Fs%2Fx%2F``.
    """
    return f"{config.sign_in_url}?{urlencode({'next': request.get_full_path()})}"


def decorate(response: HttpResponse, refusal: Refusal) -> None:
    """Add the headers of a refusal.

    Args:
        response: The answer.
        refusal: Why the request is refused.
    """
    if refusal.retry_after:
        response["Retry-After"] = str(refusal.retry_after)
    response["Cache-Control"] = "no-store"
