"""Pages of the tests."""

from django.conf import settings
from django.http import HttpResponse
from django.urls import include, path, re_path


def robots_text() -> str:
    """The robots.txt of the site of the tests."""
    return settings.ROBOTS_FILE.read_text()


def page(request):
    return HttpResponse(f"page {request.path}")


urlpatterns = [path("waf/", include("django_waf.urls")), re_path(r"^.*$", page)]
