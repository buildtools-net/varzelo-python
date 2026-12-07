from typing import TYPE_CHECKING

from .._models import RedeemResult
from .._signals import RequestInfo

if TYPE_CHECKING:
    from .._client import VarzeloClient


class TokensService:
    def __init__(self, client: "VarzeloClient") -> None:
        self._client = client

    def redeem(self, token: str, *, action: str, request: RequestInfo) -> RedeemResult:
        """Check a widget token once, for this form action. Each token works
        once, for ten minutes, from the browser and network it was issued to."""
        if not token or not 16 <= len(token) <= 64:
            return RedeemResult(valid=False, reason="missing or malformed token")
        data = self._client._post(
            "/redeem/", {"token": token, "action": action, "server": request.to_json()}
        )
        return RedeemResult.from_json(data)
