# Changelog

## v0.0.1

First release.

- `VarzeloClient` with `challenges.score/verify`, `tokens.redeem` and `policy.retrieve` (cached, last good copy, safe defaults).
- Standard-library HTTP transport: keep-alive per thread, retries only where the request provably did not arrive.
- Typed errors (`VarzeloError` and subclasses) and typed results; `py.typed`.
- Django integration (`varzelo.django`): widget relay views, `{% varzelo_scripts %}` and `{% varzelo_widget %}`, `widget_passed` / `widget_token_valid`, policy on Django's cache.
- The browser script is hosted at js.buildtools.net and pinned by version and Subresource Integrity (`varzelo._assets`: script 0.1.0, the first public release); the package ships no JavaScript.
