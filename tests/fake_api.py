"""A local HTTP server speaking the Varzelo API, for tests."""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, List, Optional, Tuple

POLICY = {
    "stage": "full",
    "enforce": True,
    "fail_open": False,
    "protected_paths": [],
    "sensitive_paths": [],
    "exempt_paths": [],
    "sensitive_actions": ["signup"],
    "bypass_networks": ["203.0.113.0/24"],
    "privacy_url": "/#privacy-policy",
    "terms_url": "/#terms-of-service",
    "fallback_url": "",
}
CHALLENGE = {
    "risk_level": "medium",
    "score": 0.4,
    "reasons": ["no browser proof yet"],
    "challenge_required": True,
    "blocked": False,
    "challenge": {
        "session_token": "s" * 24,
        "salt": "ab",
        "bits": 16,
        "expires_in_seconds": 300,
        "interactive": False,
    },
    "token": None,
    "branding": True,
}


class FakeAPI:
    def __init__(self) -> None:
        self.requests: List[Tuple[str, Dict[str, str], Dict[str, Any]]] = []
        self.overrides: Dict[str, Tuple[int, Any]] = {}
        self.tokens: Dict[str, str] = {}
        self.connections = 0
        api = self

        class Handler(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"  # keep-alive

            def setup(self) -> None:
                api.connections += 1
                super().setup()

            def log_message(self, *args: Any) -> None:
                pass

            def do_POST(self) -> None:
                body = json.loads(
                    self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}"
                )
                path = self.path.split("/detect", 1)[-1]
                api.requests.append(
                    (path, {k.lower(): v for k, v in self.headers.items()}, body)
                )
                status, data = api.answer(path, self.headers, body)
                raw = json.dumps(data).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = (
            f"http://127.0.0.1:{self.server.server_address[1]}/api/v1/varzelo/detect"
        )

    def answer(self, path: str, headers: Any, body: Dict[str, Any]) -> Tuple[int, Any]:
        if path in self.overrides:
            return self.overrides[path]
        if (
            headers.get("X-Site-Key") != "pk_test"
            or headers.get("X-Site-Secret") != "sk_test"
        ):
            return 401, {"detail": "Invalid site credentials"}
        if path == "/config/":
            return 200, POLICY
        if path == "/score/":
            return 200, CHALLENGE
        if path == "/verify/":
            token = "t" * 32
            self.tokens[token] = str(body.get("action"))
            return 200, {
                "passed": True,
                "risk_level": "low",
                "score": 0.1,
                "reasons": [],
                "clearance_ttl_seconds": 1800,
                "sensitive": False,
                "token": token,
            }
        if path == "/redeem/":
            action = self.tokens.pop(str(body.get("token")), None)
            if action is None:
                return 200, {
                    "valid": False,
                    "reason": "unknown, expired or already used token",
                }
            return 200, {
                "valid": action == body.get("action"),
                "reason": "" if action == body.get("action") else "action",
            }
        return 404, {"detail": "Not Found"}

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()


def unused_port() -> int:
    import socket

    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = int(s.getsockname()[1])
    s.close()
    return port


__all__ = ["FakeAPI", "POLICY", "CHALLENGE", "unused_port"]


def last(api: FakeAPI, path: str) -> Optional[Dict[str, Any]]:
    for p, _, body in reversed(api.requests):
        if p == path:
            return dict(body)
    return None
