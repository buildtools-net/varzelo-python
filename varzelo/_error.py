"""Exceptions raised by the Varzelo client. Catch VarzeloError for all of them."""

from typing import Optional


class VarzeloError(Exception):
    """Base class. http_status is set when Varzelo answered."""

    def __init__(self, message: str, http_status: Optional[int] = None) -> None:
        super().__init__(message)
        self.message = message
        self.http_status = http_status


class AuthenticationError(VarzeloError):
    """401: the site key or secret is wrong, or the site is inactive."""


class PermissionDeniedError(VarzeloError):
    """403: the request's host is not one of the site's domains."""


class InvalidRequestError(VarzeloError):
    """Other 4xx: the request itself was refused (malformed or oversized fields)."""


class RateLimitError(VarzeloError):
    """429: too many requests for this site key."""


class APIError(VarzeloError):
    """5xx or an unreadable answer: Varzelo could not process the request."""


class APIConnectionError(VarzeloError):
    """Varzelo could not be reached (network error, DNS, timeout)."""


# Errors that mean "Varzelo could not answer": integrations apply the site's
# fail-open setting for these, never for a definitive refusal.
UNAVAILABLE_ERRORS = (APIError, APIConnectionError, AuthenticationError, RateLimitError)
