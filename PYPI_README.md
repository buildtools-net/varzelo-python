# Varzelo for Python

Python SDK for **Varzelo™**, the bot protection by [BuildTools](https://buildtools.net): an invisible check on your forms that stops automated sign-ups, logins and spam without puzzles for people. EU-hosted, no cross-site tracking.

> **Status: alpha (0.0.1).** Varzelo has protected the forms on buildtools.net in production since December 2026. This SDK brings the same widget to Django and to any Python web app. The API may still change before 1.0.

## What it does

- **Form widget:** one tag in a form. Varzelo checks the visitor in the background and gives the form a single-use token; your server redeems it once, server-to-server. Visitors who look automated, and every form you mark as sensitive (sign-up, for example), get a short press-and-hold instead.
- **Managed from the Varzelo dashboard:** rollout stage (log-only or enforcing), sensitive forms, links and allowlist are set per site and reach your app within a minute. Your configuration holds only a site key and secret.
- **Fail-safe:** when Varzelo can't be reached, the site's fail-open setting decides; your forms never hang on it.

Learn more: [buildtools.net/bot-protection/](https://buildtools.net/bot-protection/)

## Requirements

- Python 3.12+
- Core client: no runtime dependencies (standard library only)
- Django integration: Django 5.2 LTS or newer (optional extra)

## Installation

```bash
pip install varzelo            # core client
pip install "varzelo[django]"  # with the Django integration
```

## Django

```python
# settings.py
INSTALLED_APPS += ["varzelo.django"]
VARZELO = {"SITE_KEY": "pk_...", "SITE_SECRET": "sk_..."}
# behind a proxy that sets X-Real-IP:
# VARZELO["IP_HEADER"] = "HTTP_X_REAL_IP"

# urls.py
urlpatterns += [path("varzelo/", include("varzelo.django.urls"))]
```

```django
{# base template, once #}
{% load varzelo %}{% varzelo_scripts %}

{# inside any form #}
<form method="post">{% csrf_token %}
  ...
  {% varzelo_widget "contact" %}
  <button>Send</button>
</form>
```

```python
# views.py
from varzelo.django import widget_passed

if not widget_passed(request, "contact"):
    ...  # "Please complete the security check."
```

Forms sent with `fetch` use `Varzelo.ready("#form")`, `Varzelo.token("#form")` and `Varzelo.reset("#form")` in the browser, send the token with the request, and check it with `widget_token_valid(request, token, "contact")`.

The integration handles the relay between the widget and Varzelo (the secret never reaches the browser), single-use tokens, the site's log-only stage, its fail-open setting and its allowlist.

Optional `VARZELO` keys: `ENABLED` (kill switch, default `True`), `TIMEOUT` (seconds, default `2.0`), `IP_HEADER`, `API_BASE`, `SCRIPT_BASE`.

## Plain Python

```python
import varzelo as vz

client = vz.VarzeloClient("pk_...", "sk_...")  # one per site, thread-safe

# what your server saw of the visitor (or RequestInfo.from_wsgi_environ(environ))
visitor = vz.RequestInfo.from_headers(client_ip, request_headers, path="/contact", method="POST")
policy = client.policy.retrieve()  # the site's dashboard settings, cached; never raises

if policy.bypasses(client_ip):
    ok = True
else:
    try:
        ok = client.tokens.redeem(token, action="contact", request=visitor).valid
    except (vz.APIConnectionError, vz.APIError):
        ok = policy.fail_open  # Varzelo unreachable: the site's setting decides
    if not ok and not policy.enforce:
        ok = True  # log-only stage: record it, let the visitor through
```

The browser widget also needs two relay endpoints on your site, one that starts a check (`client.challenges.score`) and one that verifies it (`client.challenges.verify`). The Django integration provides both; [`varzelo/django/views.py`](https://github.com/buildtools-net/varzelo-python/blob/main/varzelo/django/views.py) is the reference for other frameworks.

Errors are typed, all subclasses of `vz.VarzeloError`: `AuthenticationError`, `PermissionDeniedError`, `InvalidRequestError`, `RateLimitError`, `APIError`, `APIConnectionError`.

The client uses only the standard library: one keep-alive connection per thread, and no retry once a request may have reached Varzelo.

## The widget script

The widget runs one script, `varzelo-<version>.js`, served by BuildTools from `js.buildtools.net` and pinned in each SDK release by version and **Subresource Integrity**: the browser refuses it if a single byte differs from the pinned hash, so a tampered file can't run on your site. A new script version reaches you with an SDK release.

If your site sends a Content-Security-Policy, allow `script-src https://js.buildtools.net`.

## Getting a site key

Varzelo runs on BuildTools' own sites today; site keys for other websites open later. Watch the [GitHub repository](https://github.com/buildtools-net/varzelo-python) for updates.

## Security

Report vulnerabilities privately through **Report a vulnerability** on the GitHub repository's [Security tab](https://github.com/buildtools-net/varzelo-python/security), not in public issues. See [SECURITY.md](https://github.com/buildtools-net/varzelo-python/blob/main/SECURITY.md).

## License

The SDK is MIT-licensed, see [LICENSE](https://github.com/buildtools-net/varzelo-python/blob/main/LICENSE). The hosted widget script and the Varzelo service are operated by BuildTools and are not part of this package.

## Links

- Source and issues: [github.com/buildtools-net/varzelo-python](https://github.com/buildtools-net/varzelo-python)
- Changelog: [CHANGELOG.md](https://github.com/buildtools-net/varzelo-python/blob/main/CHANGELOG.md)
- Product page: [buildtools.net/bot-protection](https://buildtools.net/bot-protection/)
