"""A site's own answer to a refusal (RESPOND)."""

from django.http import HttpResponse


def respond(request, refusal):
    return HttpResponse(f"own: {refusal.kind} {refusal.name}", status=refusal.status)
