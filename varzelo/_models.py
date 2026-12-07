"""Typed results. Every field is parsed defensively: an unexpected answer
yields safe defaults, never an exception deep inside your request handler."""

import ipaddress
import re
from dataclasses import dataclass, field
from typing import Any, List, Mapping, Optional, Tuple, Union

IPNetwork = Union[ipaddress.IPv4Network, ipaddress.IPv6Network]
ACTION_PATTERN = re.compile(r"[a-z0-9_-]{1,64}")


def _strs(
    value: Any, keep: "re.Pattern[str] | None" = None, prefix: str = ""
) -> Tuple[str, ...]:
    if not isinstance(value, list):
        return ()
    out: List[str] = []
    for item in value:
        if not isinstance(item, str):
            continue
        item = item.strip()
        if (
            not item
            or (prefix and not item.startswith(prefix))
            or (keep is not None and not keep.fullmatch(item))
        ):
            continue
        out.append(item)
    return tuple(out)


def _url(value: Any) -> str:
    """Relative paths and https links only (they end up in href attributes)."""
    if isinstance(value, str) and (
        value.startswith("/") or value.startswith("https://")
    ):
        return value.strip()[:255]
    return ""


def _opt_str(value: Any) -> Optional[str]:
    return value if isinstance(value, str) and value else None


@dataclass(frozen=True)
class Challenge:
    session_token: str
    salt: str
    bits: int
    interactive: bool
    expires_in_seconds: int


@dataclass(frozen=True)
class ScoreResult:
    risk_level: str
    blocked: bool
    challenge: Optional[Challenge]
    reasons: Tuple[str, ...] = ()
    # Widget mode, no challenge needed: the form token straight away.
    token: Optional[str] = None
    # Show "Protected by Varzelo" on the widget.
    branding: bool = True

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "ScoreResult":
        ch = data.get("challenge")
        challenge = None
        if isinstance(ch, dict) and isinstance(ch.get("session_token"), str):
            challenge = Challenge(
                session_token=ch["session_token"],
                salt=str(ch.get("salt", "")),
                bits=int(ch.get("bits", 0)),
                interactive=ch.get("interactive") is True,
                expires_in_seconds=int(ch.get("expires_in_seconds", 0)),
            )
        return cls(
            risk_level=str(data.get("risk_level", "")),
            blocked=data.get("blocked") is True,
            challenge=challenge,
            reasons=_strs(data.get("reasons")),
            token=_opt_str(data.get("token")),
            branding=data.get("branding") is not False,
        )


@dataclass(frozen=True)
class VerifyResult:
    passed: bool
    risk_level: str
    clearance_ttl_seconds: int
    reasons: Tuple[str, ...] = ()
    sensitive: bool = False
    # Widget mode: the single-use form token.
    token: Optional[str] = None

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "VerifyResult":
        return cls(
            passed=data.get("passed") is True,
            risk_level=str(data.get("risk_level", "")),
            clearance_ttl_seconds=int(data.get("clearance_ttl_seconds", 0) or 0),
            reasons=_strs(data.get("reasons")),
            sensitive=data.get("sensitive") is True,
            token=_opt_str(data.get("token")),
        )


@dataclass(frozen=True)
class RedeemResult:
    valid: bool
    # For your logs only, never for the visitor.
    reason: str = ""

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> "RedeemResult":
        return cls(valid=data.get("valid") is True, reason=str(data.get("reason", "")))


@dataclass(frozen=True)
class SitePolicy:
    """The site's policy, managed in the Varzelo dashboard."""

    stage: str
    enforce: bool
    fail_open: bool
    protected_paths: Tuple[str, ...] = ()
    sensitive_paths: Tuple[str, ...] = ()
    exempt_paths: Tuple[str, ...] = ()
    sensitive_actions: Tuple[str, ...] = ()
    bypass_networks: Tuple[IPNetwork, ...] = field(default=())
    privacy_url: str = ""
    terms_url: str = ""
    fallback_url: str = ""

    @classmethod
    def from_json(cls, data: Mapping[str, Any]) -> Optional["SitePolicy"]:
        """None if the answer is not a policy. Malformed entries are dropped."""
        stage, enforce, fail_open = (
            data.get("stage"),
            data.get("enforce"),
            data.get("fail_open"),
        )
        if (
            not isinstance(stage, str)
            or not isinstance(enforce, bool)
            or not isinstance(fail_open, bool)
        ):
            return None
        nets: List[IPNetwork] = []
        for raw in _strs(data.get("bypass_networks")):
            try:
                nets.append(ipaddress.ip_network(raw, strict=False))
            except ValueError:
                continue
        return cls(
            stage=stage,
            enforce=enforce,
            fail_open=fail_open,
            protected_paths=_strs(data.get("protected_paths"), prefix="/"),
            sensitive_paths=_strs(data.get("sensitive_paths"), prefix="/"),
            exempt_paths=_strs(data.get("exempt_paths"), prefix="/"),
            sensitive_actions=_strs(data.get("sensitive_actions"), keep=ACTION_PATTERN),
            bypass_networks=tuple(nets),
            privacy_url=_url(data.get("privacy_url")),
            terms_url=_url(data.get("terms_url")),
            fallback_url=_url(data.get("fallback_url")),
        )

    def bypasses(self, ip: str) -> bool:
        """True when the visitor's IP is on the site's allowlist."""
        try:
            addr = ipaddress.ip_address(ip)
        except ValueError:
            return False
        return any(addr in net for net in self.bypass_networks)


# Never answered (new install, Varzelo unreachable from the start): enforce
# what the widget asks, nothing extra, and let visitors through on errors.
DEFAULT_POLICY = SitePolicy(stage="unknown", enforce=True, fail_open=True)
