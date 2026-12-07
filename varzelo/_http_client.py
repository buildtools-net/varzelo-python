"""
HTTP transport, standard library only: one keep-alive connection per thread
and host, JSON in and out.

Retries are limited to failures where the request provably did not reach
Varzelo: the connection could not be opened, or a reused keep-alive
connection had been closed by the server (retried once on a fresh
connection). A timeout is never retried: verify consumes a one-time session,
and a request that may have arrived must not be sent twice.
"""

import http.client
import json
import socket
import ssl
import threading
import time
from typing import Any, Dict, Mapping, Optional, Tuple
from urllib.parse import urlsplit

from ._error import APIConnectionError
from ._version import __version__

USER_AGENT = f"varzelo-python/{__version__}"
_STALE = (http.client.RemoteDisconnected, BrokenPipeError, ConnectionResetError)


class HTTPClient:
    def __init__(
        self,
        timeout: float = 2.0,
        max_retries: int = 1,
        ssl_context: Optional[ssl.SSLContext] = None,
    ) -> None:
        self.timeout = timeout
        self.max_retries = max(0, max_retries)
        self._ssl = ssl_context or ssl.create_default_context()
        self._local = threading.local()

    def _pool(self) -> Dict[Tuple[str, str, int], http.client.HTTPConnection]:
        pool = getattr(self._local, "pool", None)
        if pool is None:
            pool = {}
            self._local.pool = pool
        return pool

    def _connect(self, scheme: str, host: str, port: int) -> http.client.HTTPConnection:
        if scheme == "https":
            return http.client.HTTPSConnection(
                host, port, timeout=self.timeout, context=self._ssl
            )
        return http.client.HTTPConnection(host, port, timeout=self.timeout)

    def post_json(
        self, url: str, body: Mapping[str, Any], headers: Mapping[str, str]
    ) -> Tuple[int, Any]:
        """(status, parsed JSON or None). Raises APIConnectionError when Varzelo
        could not be reached."""
        parts = urlsplit(url)
        scheme = parts.scheme or "https"
        host = parts.hostname or ""
        port = parts.port or (443 if scheme == "https" else 80)
        path = parts.path + (f"?{parts.query}" if parts.query else "")
        payload = json.dumps(dict(body), separators=(",", ":")).encode()
        send_headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
            **headers,
        }
        key = (scheme, host, port)
        pool = self._pool()
        attempt = 0
        stale_retry_left = True
        while True:
            conn = pool.get(key)
            reused = conn is not None
            if conn is None:
                conn = self._connect(scheme, host, port)
                pool[key] = conn
            try:
                if not reused:
                    conn.connect()
            except (OSError, ssl.SSLError) as e:
                pool.pop(key, None)
                conn.close()
                if attempt < self.max_retries:
                    attempt += 1
                    time.sleep(0.2 * (2 ** (attempt - 1)))
                    continue
                raise APIConnectionError(
                    f"could not connect to {host}:{port}: {e}"
                ) from e
            try:
                conn.request("POST", path, body=payload, headers=send_headers)
                response = conn.getresponse()
                raw = response.read()
            except _STALE as e:
                pool.pop(key, None)
                conn.close()
                if reused and stale_retry_left:
                    stale_retry_left = False
                    continue
                raise APIConnectionError(f"connection to {host} closed: {e}") from e
            except (socket.timeout, TimeoutError) as e:
                pool.pop(key, None)
                conn.close()
                raise APIConnectionError(
                    f"timeout after {self.timeout}s talking to {host}"
                ) from e
            except (OSError, http.client.HTTPException) as e:
                pool.pop(key, None)
                conn.close()
                raise APIConnectionError(f"error talking to {host}: {e}") from e
            if response.getheader("Connection", "").lower() == "close":
                pool.pop(key, None)
                conn.close()
            try:
                data = json.loads(raw) if raw else None
            except ValueError:
                data = None
            return response.status, data

    def close(self) -> None:
        for conn in self._pool().values():
            conn.close()
        self._pool().clear()
