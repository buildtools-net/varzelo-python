"""The site policy (dashboard-managed), cached.

Lookup: the cache (CACHE_SECONDS) -> Varzelo -> the last good copy
(LAST_GOOD_SECONDS) -> DEFAULT_POLICY. A failed fetch caches its fallback
for CACHE_SECONDS, so an outage costs one attempt per minute, not one per
request. The cache is pluggable (PolicyCache): in-memory by default, the
framework's shared cache in integrations.
"""

import threading
import time
from typing import TYPE_CHECKING, Any, Dict, Optional, Protocol, Tuple

from .._error import UNAVAILABLE_ERRORS, VarzeloError
from .._models import DEFAULT_POLICY, SitePolicy

if TYPE_CHECKING:
    from .._client import VarzeloClient

CACHE_SECONDS = 60
LAST_GOOD_SECONDS = 7 * 24 * 3600


class PolicyCache(Protocol):
    def get(self, key: str) -> Optional[Dict[str, Any]]: ...

    def set(self, key: str, value: Dict[str, Any], seconds: int) -> None: ...

    def delete(self, key: str) -> None: ...


class MemoryCache:
    """Per-process cache (the default). Thread-safe."""

    def __init__(self) -> None:
        self._data: Dict[str, Tuple[float, Dict[str, Any]]] = {}
        self._lock = threading.Lock()

    def get(self, key: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            hit = self._data.get(key)
            if hit is None or hit[0] < time.monotonic():
                self._data.pop(key, None)
                return None
            return hit[1]

    def set(self, key: str, value: Dict[str, Any], seconds: int) -> None:
        with self._lock:
            self._data[key] = (time.monotonic() + seconds, dict(value))

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)


class PolicyService:
    def __init__(
        self, client: "VarzeloClient", cache: Optional[PolicyCache] = None
    ) -> None:
        self._client = client
        self.cache: PolicyCache = cache or MemoryCache()

    @property
    def _key(self) -> str:
        return f"varzelo:policy:{self._client.site_key}"

    def retrieve(self) -> SitePolicy:
        """The current policy; never raises (falls back as described above)."""
        cached = self._safe_get(self._key)
        if cached is not None:
            return SitePolicy.from_json(cached) or DEFAULT_POLICY
        try:
            fetched = self._client._post("/config/", {})
        except VarzeloError as e:
            if not isinstance(e, UNAVAILABLE_ERRORS):
                raise
            fetched = None
        if isinstance(fetched, dict) and SitePolicy.from_json(fetched) is not None:
            self._safe_set(self._key, fetched, CACHE_SECONDS)
            self._safe_set(self._key + ":last_good", fetched, LAST_GOOD_SECONDS)
            return SitePolicy.from_json(fetched) or DEFAULT_POLICY
        last_good = self._safe_get(self._key + ":last_good")
        if last_good is not None:
            self._safe_set(self._key, last_good, CACHE_SECONDS)
            return SitePolicy.from_json(last_good) or DEFAULT_POLICY
        self._safe_set(
            self._key,
            {"stage": DEFAULT_POLICY.stage, "enforce": True, "fail_open": True},
            CACHE_SECONDS,
        )
        return DEFAULT_POLICY

    def invalidate(self) -> None:
        try:
            self.cache.delete(self._key)
        except Exception:
            pass

    def _safe_get(self, key: str) -> Optional[Dict[str, Any]]:
        try:
            value = self.cache.get(key)
        except Exception:  # a cache outage behaves as a miss
            return None
        return value if isinstance(value, dict) else None

    def _safe_set(self, key: str, value: Dict[str, Any], seconds: int) -> None:
        try:
            self.cache.set(key, value, seconds)
        except Exception:
            pass
