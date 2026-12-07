"""Django integration: relay views, widget_passed, template tags."""

import json
from typing import Iterator

import pytest
from django.conf import settings

from .fake_api import POLICY, FakeAPI

if not settings.configured:
    settings.configure(
        DEBUG=False,
        SECRET_KEY="test",
        ALLOWED_HOSTS=["*"],
        ROOT_URLCONF="tests.urls",
        INSTALLED_APPS=["varzelo.django"],
        CACHES={
            "default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}
        },
        TEMPLATES=[
            {
                "BACKEND": "django.template.backends.django.DjangoTemplates",
                "APP_DIRS": True,
            }
        ],
        VARZELO={
            "SITE_KEY": "pk_test",
            "SITE_SECRET": "sk_test",
            "API_BASE": "http://127.0.0.1:1/none",
        },
    )
    import django

    django.setup()

from django.core.cache import cache  # noqa: E402
from django.template import Context, Template  # noqa: E402
from django.test import Client, RequestFactory, override_settings  # noqa: E402

from varzelo.django import (  # noqa: E402
    conf as vconf,
    widget_passed,
    widget_token_valid,
)


@pytest.fixture
def site(api: FakeAPI) -> Iterator[FakeAPI]:
    cache.clear()
    vconf._client.cache_clear()
    with override_settings(
        VARZELO={"SITE_KEY": "pk_test", "SITE_SECRET": "sk_test", "API_BASE": api.base}
    ):
        yield api
    cache.clear()
    vconf._client.cache_clear()


def post_json(client: Client, url: str, body: object) -> "tuple[int, dict]":  # type: ignore[type-arg]
    r = client.post(
        url,
        data=json.dumps(body),
        content_type="application/json",
        HTTP_USER_AGENT="Mozilla/5.0",
    )
    return r.status_code, json.loads(r.content)


def test_widget_flow_end_to_end(site: FakeAPI) -> None:
    c = Client()
    status, data = post_json(c, "/varzelo/widget/", {"action": "contact"})
    assert (
        status == 200
        and data["challenge"]["verifyUrl"] == "/varzelo/verify/"
        and data["branding"] is True
    )
    status, data = post_json(
        c,
        "/varzelo/verify/",
        {
            "session_token": data["challenge"]["sessionToken"],
            "nonce": "1",
            "signals": {"engine": "chromium"},
            "action": "contact",
        },
    )
    assert status == 200 and data["ok"] is True and data["token"]
    request = RequestFactory().post(
        "/contact/", {"varzelo-token": data["token"]}, HTTP_USER_AGENT="Mozilla/5.0"
    )
    assert widget_passed(request, "contact") is True
    assert widget_passed(request, "contact") is False  # single use


def test_sensitive_action_is_decided_by_the_policy(site: FakeAPI) -> None:
    post_json(Client(), "/varzelo/widget/", {"action": "signup", "sensitive": False})
    assert (
        site.requests[-1][2]["sensitive"] is True
    )  # policy: signup is sensitive; the page cannot override
    post_json(Client(), "/varzelo/widget/", {"action": "contact"})
    assert site.requests[-1][2]["sensitive"] is False


def test_bad_action_refused(site: FakeAPI) -> None:
    assert post_json(Client(), "/varzelo/widget/", {"action": "Contact Us!"})[0] == 400


def test_empty_token_against_healthy_and_down_varzelo(site: FakeAPI) -> None:
    rf = RequestFactory()
    req = rf.post("/x/", {}, HTTP_USER_AGENT="Mozilla/5.0")
    assert (
        widget_token_valid(req, "", "contact") is False
    )  # healthy: a bot skipping the widget
    site.overrides["/redeem/"] = (503, {"detail": "down"})
    assert widget_token_valid(req, "", "contact") is False  # policy fail_open is False
    site.overrides["/config/"] = (200, {**POLICY, "fail_open": True})
    cache.clear()
    assert (
        widget_token_valid(req, "", "contact") is True
    )  # down + fail-open: let through


def test_log_only_and_allowlist(site: FakeAPI) -> None:
    rf = RequestFactory()
    site.overrides["/config/"] = (200, {**POLICY, "stage": "shadow", "enforce": False})
    assert (
        widget_token_valid(rf.post("/x/", {}), "x" * 32, "contact") is True
    )  # refused, but log-only
    cache.clear()
    site.overrides["/config/"] = (200, POLICY)
    allowlisted = rf.post("/x/", {}, REMOTE_ADDR="203.0.113.7")
    assert widget_token_valid(allowlisted, "", "contact") is True


def test_disabled_without_credentials() -> None:
    with override_settings(VARZELO={}):
        assert (
            widget_token_valid(RequestFactory().post("/x/", {}), "", "contact") is True
        )
        assert post_json(Client(), "/varzelo/widget/", {"action": "contact"})[1] == {
            "token": "",
            "branding": True,
        }


def test_template_tags(site: FakeAPI) -> None:
    html = Template(
        '{% load varzelo %}{% varzelo_scripts %}<form>{% varzelo_widget "contact" %}</form>'
    ).render(Context())
    from varzelo._assets import SCRIPT_INTEGRITY, SCRIPT_VERSION

    assert html.count("<script") == 1
    assert (
        f'src="https://js.buildtools.net/varzelo/v1/varzelo-{SCRIPT_VERSION}.js"'
        in html
    )
    assert (
        f'integrity="{SCRIPT_INTEGRITY}"' in html and 'crossorigin="anonymous"' in html
    )
    assert (
        'data-varzelo="contact"' in html and 'data-endpoint="/varzelo/widget/"' in html
    )
    assert 'data-privacy="/#privacy-policy"' in html and 'name="varzelo-token"' in html
