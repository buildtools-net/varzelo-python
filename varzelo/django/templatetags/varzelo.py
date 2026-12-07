"""{% load varzelo %} ... {% varzelo_scripts %} (once, base template) and
{% varzelo_widget "contact" %} (inside any form)."""

from django import template
from django.urls import reverse
from django.utils.html import format_html
from django.utils.safestring import SafeString

from ..._assets import SCRIPT_BASE, SCRIPT_INTEGRITY, script_url
from ..conf import _settings, get_policy
from ..widget import TOKEN_FIELD

register = template.Library()


@register.simple_tag
def varzelo_widget(action: str) -> SafeString:
    """A widget box for one form action; place it inside the form."""
    policy = get_policy()
    return format_html(
        '<div class="varzelo-widget" data-varzelo="{}" data-endpoint="{}" data-privacy="{}" data-terms="{}">'
        '<input type="hidden" name="{}" value="">'
        "<noscript>JavaScript is required for the security check.</noscript>"
        "</div>",
        action,
        reverse("varzelo:widget"),
        policy.privacy_url,
        policy.terms_url,
        TOKEN_FIELD,
    )


@register.simple_tag
def varzelo_scripts() -> SafeString:
    """The hosted Varzelo script, once per page, pinned by Subresource
    Integrity (varzelo._assets). VARZELO["SCRIPT_BASE"] may point elsewhere
    (tests, a mirror); the integrity check applies wherever it is served from."""
    base = str(_settings().get("SCRIPT_BASE", SCRIPT_BASE))
    return format_html(
        '<script src="{}" integrity="{}" crossorigin="anonymous" referrerpolicy="strict-origin" defer></script>',
        script_url(base),
        SCRIPT_INTEGRITY,
    )
