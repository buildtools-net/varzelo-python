"""The relay between the widget in the browser and Varzelo: the browser only
ever talks to your site; the site key and secret never leave your server."""

import json
import logging
import re
import secrets
from typing import Any, Dict, Optional

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .._error import UNAVAILABLE_ERRORS, InvalidRequestError, PermissionDeniedError
from .conf import client_ip, enabled, get_client, get_policy, request_info

logger = logging.getLogger("varzelo")

ACTION_PATTERN = re.compile(r"[a-z0-9_-]{1,64}")
MAX_BODY_BYTES = 32 * 1024
_OUTAGE = (*UNAVAILABLE_ERRORS, PermissionDeniedError)


def _action(value: object) -> Optional[str]:
    return value if isinstance(value, str) and ACTION_PATTERN.fullmatch(value) else None


def _body(request: HttpRequest, limit: int) -> Optional[Dict[str, Any]]:
    if len(request.body) > limit:
        return None
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _no_store(response: HttpResponse) -> HttpResponse:
    response["Cache-Control"] = "no-store"
    return response


@csrf_exempt
@require_POST
def widget_view(request: HttpRequest) -> HttpResponse:
    """Start of a widget check: the challenge to solve, a token straight away,
    or a block."""
    if not enabled():
        return JsonResponse({"token": "", "branding": True})
    data = _body(request, 1024)
    action = _action(data.get("action") if data else None)
    if action is None:
        return JsonResponse({"error": "bad action"}, status=400)
    policy = get_policy()
    ip = client_ip(request)
    if policy.bypasses(ip):
        return JsonResponse({"token": "", "branding": True})
    try:
        result = get_client().challenges.score(
            request_info(request),
            action=action,
            sensitive=action in policy.sensitive_actions,
        )
    except _OUTAGE as e:
        logger.error(f"[varzelo] score unavailable: {e}")
        if policy.fail_open:
            return JsonResponse({"token": "", "branding": True})
        return JsonResponse({"retry": True}, status=503)
    except InvalidRequestError as e:
        logger.error(f"[varzelo] score refused: {e}")
        return JsonResponse({"retry": True}, status=503)
    if result.blocked and not policy.enforce:
        logger.info(
            f"[varzelo] log-only would=block widget ip={ip} action={action} reasons={list(result.reasons)}"
        )
        return JsonResponse({"token": "", "branding": result.branding})
    if result.blocked:
        reference = secrets.token_hex(6)
        logger.warning(
            f"[varzelo] widget blocked ref={reference} ip={ip} action={action} reasons={list(result.reasons)}"
        )
        return JsonResponse(
            {"blocked": True, "reference": reference, "branding": result.branding},
            status=403,
        )
    if result.challenge is None:
        return JsonResponse({"token": result.token or "", "branding": result.branding})
    ch = result.challenge
    return _no_store(
        JsonResponse(
            {
                "branding": result.branding,
                "challenge": {
                    "sessionToken": ch.session_token,
                    "salt": ch.salt,
                    "bits": ch.bits,
                    "interactive": ch.interactive,
                    "verifyUrl": reverse("varzelo:verify"),
                    "action": action,
                },
            }
        )
    )


@csrf_exempt
@require_POST
def verify_view(request: HttpRequest) -> HttpResponse:
    """The solved check from the widget; answers with the single-use token."""
    if not enabled():
        return JsonResponse({"ok": True, "token": ""})
    data = _body(request, MAX_BODY_BYTES)
    if data is None:
        return JsonResponse({"ok": False}, status=400)
    action = _action(data.get("action"))
    token, nonce, signals = (
        data.get("session_token"),
        data.get("nonce"),
        data.get("signals"),
    )
    if (
        action is None
        or not isinstance(token, str)
        or not isinstance(nonce, str)
        or not isinstance(signals, dict)
    ):
        return JsonResponse({"ok": False}, status=400)
    policy = get_policy()
    try:
        result = get_client().challenges.verify(
            token, nonce, signals, request_info(request), action=action
        )
    except _OUTAGE as e:
        logger.error(f"[varzelo] verify unavailable: {e}")
        if policy.fail_open:
            return JsonResponse({"ok": True, "token": ""})
        return JsonResponse({"ok": False, "retry": True}, status=503)
    except InvalidRequestError:
        result = None
    if result is None or not result.passed:
        reference = secrets.token_hex(6)
        reasons = list(result.reasons) if result else ["malformed check"]
        logger.warning(
            f"[varzelo] challenge failed ref={reference} ip={client_ip(request)} action={action} reasons={reasons}"
        )
        if not policy.enforce:
            return JsonResponse(
                {"ok": True, "token": ""}
            )  # log-only: the form check lets it through too
        return JsonResponse({"ok": False, "reference": reference}, status=403)
    return _no_store(JsonResponse({"ok": True, "token": result.token or ""}))
