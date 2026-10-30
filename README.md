# varzelo-python

Python SDK for **Varzelo**, the bot protection by [BuildTools](https://buildtools.net): an invisible check on your forms that stops automated sign-ups, logins and spam without puzzles for people. EU-hosted, no cross-site tracking.

> **Status: pre-release.** The first version (0.0.1) is being prepared. The API below is the planned interface and may still change before 1.0.

## What it does

- **Form widget:** add one tag to a form; Varzelo checks the visitor in the background and gives the form a single-use token. Your server redeems it once, server-to-server.
- **Full-page protection:** put sensitive pages (checkout, payouts) behind a short check.
- **Managed from the dashboard:** stage (log-only or enforcing), sensitive forms, protected paths, links and allowlist are set per site in the Varzelo dashboard and reach your app within a minute. Your configuration holds only a site key and secret.

Learn more: [buildtools.net/bot-protection](https://buildtools.net/bot-protection/)

## Requirements

- Python 3.12+
- No runtime dependencies for the core client (standard library only)
- Django integration: Django 5.2 LTS or newer (optional extra)

## Installation

```bash
pip install varzelo            # core client
pip install "varzelo[django]"  # with the Django integration
```

## Usage

### Plain Python

```python
import varzelo

client = varzelo.VarzeloClient("pk_...", "sk_...")

result = client.tokens.redeem(token, action="contact", ip=client_ip, user_agent=user_agent)
if not result.valid:
    raise PermissionError("Please complete the security check.")
```

Errors are typed: `varzelo.AuthenticationError`, `varzelo.APIConnectionError`, `varzelo.InvalidRequestError`, `varzelo.RateLimitError`, all subclasses of `varzelo.VarzeloError`.

### Django

```python
# settings.py
INSTALLED_APPS += ["varzelo.django"]
VARZELO = {"SITE_KEY": "pk_...", "SITE_SECRET": "sk_..."}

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

Forms submitted with `fetch` (JSON) use `Varzelo.ready()`, `Varzelo.token()` and `Varzelo.reset()` in the browser and `widget_token_valid(request, token, action)` on the server.

## Getting a site key

Varzelo is currently available on BuildTools' own sites; site keys for other websites will open with the first release. Follow this repository for updates.

## Security

Please report vulnerabilities privately through GitHub's **Report a vulnerability** (Security tab), not in public issues.

## License

MIT, see [LICENSE](LICENSE). The SDK is open source; the Varzelo service it connects to is operated by BuildTools.
