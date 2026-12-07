"""Check a Varzelo widget token in any Python web app (WSGI shown)."""

from typing import Any, Callable, Iterable, Mapping
from urllib.parse import parse_qs

import varzelo as vz

client = vz.VarzeloClient("pk_...", "sk_...")


def app(
    environ: Mapping[str, Any], start_response: Callable[..., Any]
) -> Iterable[bytes]:
    form = parse_qs(
        environ["wsgi.input"].read(int(environ.get("CONTENT_LENGTH") or 0)).decode()
    )
    token = form.get("varzelo-token", [""])[0]
    visitor = vz.RequestInfo.from_wsgi_environ(environ)
    try:
        ok = client.tokens.redeem(token, action="contact", request=visitor).valid
    except vz.APIConnectionError:
        ok = (
            client.policy.retrieve().fail_open
        )  # Varzelo unreachable: the site's setting decides
    start_response(
        "200 OK" if ok else "403 Forbidden", [("Content-Type", "text/plain")]
    )
    return [b"sent" if ok else b"Please complete the security check."]
