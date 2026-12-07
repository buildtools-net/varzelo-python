"""
Server-side check of the form widget.

    Classic form POST:   if not widget_passed(request, "contact"): ...
    JSON (fetch) body:   if not widget_token_valid(request, data.get("varzelo_token", ""), "contact"): ...
"""

import logging

from django.http import HttpRequest

from .._error import UNAVAILABLE_ERRORS, InvalidRequestError, PermissionDeniedError
from .conf import client_ip, enabled, get_client, get_policy, request_info

logger = logging.getLogger("varzelo")

TOKEN_FIELD = "varzelo-token"
# Stands in for a missing token to ask Varzelo whether it is reachable.
EMPTY_TOKEN_PROBE = "0" * 32


def widget_passed(request: HttpRequest, action: str) -> bool:
    """Classic form POST: the token comes in the "varzelo-token" field."""
    return widget_token_valid(request, str(request.POST.get(TOKEN_FIELD, "")), action)


def widget_token_valid(request: HttpRequest, token: str, action: str) -> bool:
    """True when the token is valid for this action (each token works once).
    Varzelo disabled or the visitor allowlisted: True. Varzelo unreachable:
    the site's fail-open setting decides. Log-only stage: refusals are logged,
    the form passes."""
    if not enabled():
        return True
    policy = get_policy()
    ip = client_ip(request)
    if policy.bypasses(ip):
        return True
    info = request_info(request)
    client = get_client()
    try:
        if token:
            passed = client.tokens.redeem(token, action=action, request=info).valid
        else:
            # The widget sends an empty token when Varzelo was down. Accept it
            # only if Varzelo is unreachable now (and fail-open is on): a bot
            # skipping the widget against a healthy Varzelo is refused.
            client.tokens.redeem(EMPTY_TOKEN_PROBE, action=action, request=info)
            passed = False
    except (*UNAVAILABLE_ERRORS, PermissionDeniedError) as e:
        logger.error(f"[varzelo] token check unavailable ({action}): {e}")
        passed = policy.fail_open
    except InvalidRequestError:
        passed = False
    if not passed and not policy.enforce:
        logger.info(f"[varzelo] log-only would=refuse widget action={action} ip={ip}")
        return True
    if not passed:
        logger.info(f"[varzelo] widget token refused action={action} ip={ip}")
    return passed
