from typing import TYPE_CHECKING, Any, Dict, Mapping, Optional

from .._models import ScoreResult, VerifyResult
from .._signals import RequestInfo

if TYPE_CHECKING:
    from .._client import VarzeloClient


class ChallengesService:
    """Scoring a visitor and verifying the browser check (used by the
    integrations' relay; most apps never call these directly)."""

    def __init__(self, client: "VarzeloClient") -> None:
        self._client = client

    def score(
        self,
        request: RequestInfo,
        *,
        action: Optional[str] = None,
        sensitive: bool = False,
    ) -> ScoreResult:
        body: Dict[str, Any] = {"server": request.to_json(), "sensitive": sensitive}
        if action:
            body["action"] = action
        return ScoreResult.from_json(self._client._post("/score/", body))

    def verify(
        self,
        session_token: str,
        nonce: str,
        signals: Mapping[str, Any],
        request: RequestInfo,
        *,
        action: Optional[str] = None,
    ) -> VerifyResult:
        body: Dict[str, Any] = {
            "session_token": session_token,
            "nonce": nonce,
            "server": request.to_json(),
            "client": dict(signals),
        }
        if action:
            body["action"] = action
        return VerifyResult.from_json(self._client._post("/verify/", body))
