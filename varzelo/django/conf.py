"""
Settings, the shared client and the site policy for Django.

    VARZELO = {
        "SITE_KEY": "pk_...",
        "SITE_SECRET": "sk_...",
        # optional
        "ENABLED": True,          # kill switch
        "API_BASE": "...",        # defaults to Varzelo's production API
        "TIMEOUT": 2.0,
        "IP_HEADER": "HTTP_X_REAL_IP",  # behind a proxy that sets it; default REMOTE_ADDR
    }

Everything else (stage, fail-open, sensitive actions, links, allowlist) is
managed per site in the Varzelo dashboard.
"""

import os
from functools import lru_cache
from typing import Any, Dict, Mapping, Optional

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest

from .._client import DEFAULT_API_BASE, VarzeloClient
from .._models import DEFAULT_POLICY, SitePolicy
from .._signals import RequestInfo


def _settings() -> Mapping[str, Any]:
    value = getattr(settings, "VARZELO", {}) or {}
    return value if isinstance(value, Mapping) else {}


def enabled() -> bool:
    s = _settings()
    return (
        bool(s.get("ENABLED", True))
        and bool(s.get("SITE_KEY"))
        and bool(s.get("SITE_SECRET"))
    )


class DjangoPolicyCache:
    """The policy cache on Django's default cache, shared by all workers."""

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        value = cache.get(key)
        return value if isinstance(value, dict) else None

    def set(self, key: str, value: Dict[str, Any], seconds: int) -> None:
        cache.set(key, value, seconds)

    def delete(self, key: str) -> None:
        cache.delete(key)


@lru_cache(maxsize=4)
def _client(
    site_key: str, site_secret: str, api_base: str, timeout: float
) -> VarzeloClient:
    return VarzeloClient(
        site_key,
        site_secret,
        api_base=api_base,
        timeout=timeout,
        policy_cache=DjangoPolicyCache(),
    )


def get_client() -> VarzeloClient:
    s = _settings()
    return _client(
        str(s["SITE_KEY"]),
        str(s["SITE_SECRET"]),
        str(s.get("API_BASE", DEFAULT_API_BASE)),
        float(s.get("TIMEOUT", 2.0)),
    )


def get_policy() -> SitePolicy:
    return get_client().policy.retrieve() if enabled() else DEFAULT_POLICY


def client_ip(request: HttpRequest) -> str:
    header = _settings().get("IP_HEADER")
    if header:
        value = str(request.META.get(str(header), "")).split(",")[0].strip()
        if value:
            return value
    return str(request.META.get("REMOTE_ADDR", ""))


def request_info(request: HttpRequest) -> RequestInfo:
    # Development servers copy os.environ into META: exact copies are config.
    info = RequestInfo.from_wsgi_environ(
        request.META, ip=client_ip(request), skip=os.environ
    )
    return RequestInfo(
        ip=info.ip,
        user_agent=info.user_agent,
        headers=info.headers,
        host=info.host,
        path=request.path,
        method=request.method or "GET",
        insecure_context=not request.is_secure(),
    )
