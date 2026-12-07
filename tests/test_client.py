import pytest

import varzelo as vz
from varzelo import RequestInfo, VarzeloClient

from .fake_api import FakeAPI, last, unused_port

REQ = RequestInfo.from_headers(
    "198.51.100.4",
    {
        "User-Agent": "Mozilla/5.0",
        "Host": "example.org",
        "Cookie": "sessionid=secret",
        "Accept-Language": "en",
    },
)


def client_for(api: FakeAPI, **kw: object) -> VarzeloClient:
    return VarzeloClient("pk_test", "sk_test", api_base=api.base, **kw)  # type: ignore[arg-type]


def test_signals_drop_credentials_and_keep_headers() -> None:
    body = REQ.to_json()
    assert (
        "cookie" not in body["headers"] and body["headers"]["accept-language"] == "en"
    )
    assert (body["ip"], body["user_agent"], body["host"]) == (
        "198.51.100.4",
        "Mozilla/5.0",
        "example.org",
    )


def test_auth_headers_and_keep_alive(api: FakeAPI) -> None:
    client = client_for(api)
    for _ in range(3):
        client.policy.invalidate()
        client.policy.retrieve()
    _, headers, _ = api.requests[0]
    assert headers["x-site-key"] == "pk_test" and headers["x-site-secret"] == "sk_test"
    assert headers["user-agent"].startswith("varzelo-python/")
    assert api.connections == 1  # one connection reused for all three calls
    assert "sk_test" not in repr(client)


def test_score_verify_redeem_round_trip(api: FakeAPI) -> None:
    client = client_for(api)
    score = client.challenges.score(REQ, action="contact")
    assert score.challenge is not None and score.challenge.bits == 16 and last(api, "/score/")["action"] == "contact"  # type: ignore[index]
    verified = client.challenges.verify(
        score.challenge.session_token,
        "123",
        {"engine": "chromium"},
        REQ,
        action="contact",
    )
    assert verified.passed and verified.token
    assert (
        client.tokens.redeem(verified.token, action="contact", request=REQ).valid
        is True
    )
    again = client.tokens.redeem(verified.token, action="contact", request=REQ)
    assert again.valid is False and "already used" in again.reason
    assert (
        client.tokens.redeem("", action="contact", request=REQ).valid is False
    )  # never sent


@pytest.mark.parametrize(
    "status,error",
    [
        (401, vz.AuthenticationError),
        (403, vz.PermissionDeniedError),
        (422, vz.InvalidRequestError),
        (429, vz.RateLimitError),
        (500, vz.APIError),
    ],
)
def test_error_mapping(api: FakeAPI, status: int, error: type[vz.VarzeloError]) -> None:
    api.overrides["/score/"] = (status, {"detail": "nope"})
    with pytest.raises(error) as exc:
        client_for(api).challenges.score(REQ)
    assert exc.value.http_status == status and isinstance(exc.value, vz.VarzeloError)


def test_unreachable_is_a_connection_error() -> None:
    client = VarzeloClient(
        "pk_test",
        "sk_test",
        api_base=f"http://127.0.0.1:{unused_port()}/x",
        max_retries=1,
    )
    with pytest.raises(vz.APIConnectionError):
        client.challenges.score(REQ)


def test_policy_cache_last_good_and_defaults(api: FakeAPI) -> None:
    client = client_for(api)
    policy = client.policy.retrieve()
    assert policy.sensitive_actions == ("signup",) and policy.fail_open is False
    assert policy.bypasses("203.0.113.9") and not policy.bypasses("198.51.100.4")
    calls = len(api.requests)
    client.policy.retrieve()
    assert len(api.requests) == calls  # cached
    client.policy.invalidate()
    api.overrides["/config/"] = (503, {"detail": "down"})
    assert client.policy.retrieve().stage == "full"  # last good copy
    fresh = client_for(api)
    fresh.policy.cache = type(client.policy.cache)()  # empty cache, no last good copy
    assert fresh.policy.retrieve() == vz.DEFAULT_POLICY


def test_policy_drops_malformed_entries() -> None:
    policy = vz.SitePolicy.from_json(
        {
            "stage": "full",
            "enforce": True,
            "fail_open": True,
            "protected_paths": ["/ok/", "nope"],
            "sensitive_actions": ["signup", "Bad!"],
            "bypass_networks": ["x"],
            "terms_url": "javascript:alert(1)",
        }
    )
    assert (
        policy is not None
        and policy.protected_paths == ("/ok/",)
        and policy.sensitive_actions == ("signup",)
    )
    assert policy.bypass_networks == () and policy.terms_url == ""
    assert vz.SitePolicy.from_json({"stage": 1}) is None
