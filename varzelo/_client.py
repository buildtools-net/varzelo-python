from typing import Any, Dict, Mapping, Optional

from ._error import (
    APIError,
    AuthenticationError,
    InvalidRequestError,
    PermissionDeniedError,
    RateLimitError,
)
from ._http_client import HTTPClient
from ._services import ChallengesService, PolicyCache, PolicyService, TokensService

DEFAULT_API_BASE = "https://api.buildtools.net/api/v1/varzelo/detect"


class VarzeloClient:
    """
    client = VarzeloClient("pk_...", "sk_...")
    client.tokens.redeem(token, action="contact", request=RequestInfo(...))
    client.policy.retrieve()
    client.challenges.score(...) / .verify(...)   (used by the integrations)

    One client per site; safe to share across threads.
    """

    def __init__(
        self,
        site_key: str,
        site_secret: str,
        *,
        api_base: str = DEFAULT_API_BASE,
        timeout: float = 2.0,
        max_retries: int = 1,
        policy_cache: Optional[PolicyCache] = None,
        http_client: Optional[HTTPClient] = None,
    ) -> None:
        if not site_key or not site_secret:
            raise ValueError("site_key and site_secret are required")
        self.site_key = site_key
        self._site_secret = site_secret
        self.api_base = api_base.rstrip("/")
        self._http = http_client or HTTPClient(timeout=timeout, max_retries=max_retries)
        self.challenges = ChallengesService(self)
        self.tokens = TokensService(self)
        self.policy = PolicyService(self, policy_cache)

    def __repr__(self) -> str:  # never shows the secret
        return f"VarzeloClient(site_key={self.site_key!r}, api_base={self.api_base!r})"

    def _post(self, path: str, body: Mapping[str, Any]) -> Dict[str, Any]:
        status, data = self._http.post_json(
            f"{self.api_base}{path}",
            body,
            {"X-Site-Key": self.site_key, "X-Site-Secret": self._site_secret},
        )
        if status == 200 and isinstance(data, dict):
            return data
        detail = data.get("detail") if isinstance(data, dict) else None
        message = f"{path}: HTTP {status}" + (f": {detail}" if detail else "")
        if status == 401:
            raise AuthenticationError(
                message + " (check the site key and secret)", status
            )
        if status == 403:
            raise PermissionDeniedError(message, status)
        if status == 429:
            raise RateLimitError(message, status)
        if 400 <= status < 500:
            raise InvalidRequestError(message, status)
        raise APIError(
            message if status != 200 else f"{path}: unreadable answer", status
        )

    def close(self) -> None:
        self._http.close()
