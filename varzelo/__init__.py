"""Varzelo: bot protection by BuildTools. https://buildtools.net/bot-protection/"""

from ._client import DEFAULT_API_BASE, VarzeloClient
from ._error import (
    APIConnectionError,
    APIError,
    AuthenticationError,
    InvalidRequestError,
    PermissionDeniedError,
    RateLimitError,
    VarzeloError,
)
from ._models import (
    DEFAULT_POLICY,
    Challenge,
    RedeemResult,
    ScoreResult,
    SitePolicy,
    VerifyResult,
)
from ._signals import RequestInfo
from ._version import __version__

__all__ = [
    "DEFAULT_API_BASE",
    "DEFAULT_POLICY",
    "APIConnectionError",
    "APIError",
    "AuthenticationError",
    "Challenge",
    "InvalidRequestError",
    "PermissionDeniedError",
    "RateLimitError",
    "RedeemResult",
    "RequestInfo",
    "ScoreResult",
    "SitePolicy",
    "VarzeloClient",
    "VarzeloError",
    "VerifyResult",
    "__version__",
]
