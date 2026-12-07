"""What your server saw of the visitor's request, in the form Varzelo scores.
Framework-free: build it from a headers mapping or a WSGI environ."""

from dataclasses import dataclass, field
from typing import Any, Dict, Mapping, Optional

# Never sent to Varzelo: credentials and session material.
STRIPPED_HEADERS = frozenset(
    {
        "cookie",
        "authorization",
        "proxy-authorization",
        "x-csrftoken",
        "x-api-key",
        "x-site-key",
        "x-site-secret",
    }
)
MAX_HEADERS = 60
MAX_HEADER_VALUE = 1000


@dataclass(frozen=True)
class RequestInfo:
    ip: str
    user_agent: str = ""
    headers: Dict[str, str] = field(default_factory=dict)
    host: str = ""
    path: str = "/"
    method: str = "GET"
    # Plain-HTTP page: browsers omit some headers there (not a bot sign).
    insecure_context: bool = False

    @classmethod
    def from_headers(
        cls,
        ip: str,
        headers: Mapping[str, str],
        *,
        path: str = "/",
        method: str = "GET",
        secure: bool = True,
    ) -> "RequestInfo":
        clean: Dict[str, str] = {}
        for name, value in headers.items():
            key = str(name).lower().replace("_", "-")
            if key in STRIPPED_HEADERS or len(clean) >= MAX_HEADERS:
                continue
            clean[key] = str(value)[:MAX_HEADER_VALUE]
        return cls(
            ip=ip,
            user_agent=clean.get("user-agent", ""),
            headers=clean,
            host=clean.get("host", ""),
            path=path,
            method=method,
            insecure_context=not secure,
        )

    @classmethod
    def from_wsgi_environ(
        cls,
        environ: Mapping[str, Any],
        ip: Optional[str] = None,
        skip: Optional[Mapping[str, Any]] = None,
    ) -> "RequestInfo":
        """ip: the client address as your proxy setup defines it (default
        REMOTE_ADDR). skip: entries that are not headers even though they
        start with HTTP_ (development servers copy os.environ into the
        environ; pass os.environ to drop exact copies)."""
        headers: Dict[str, str] = {}
        for key, value in environ.items():
            if not isinstance(key, str) or not key.startswith("HTTP_"):
                continue
            if skip is not None and skip.get(key) == value:
                continue
            headers[key[5:]] = str(value)
        secure = environ.get("wsgi.url_scheme") == "https"
        return cls.from_headers(
            ip or str(environ.get("REMOTE_ADDR", "")),
            headers,
            path=str(environ.get("PATH_INFO", "/")),
            method=str(environ.get("REQUEST_METHOD", "GET")),
            secure=secure,
        )

    def to_json(self) -> Dict[str, Any]:
        return {
            "ip": self.ip[:45],
            "host": self.host[:255],
            "user_agent": self.user_agent[:2000],
            "headers": dict(self.headers),
            "request_path": self.path[:500],
            "method": self.method[:10],
            "insecure_context": self.insecure_context,
        }
