# Contributing

```bash
pip install -e ".[django,dev]"
pytest
mypy --strict varzelo tests
```

- Python 3.12+; no runtime dependencies in the core client (standard library only).
- Every change keeps `mypy --strict` clean and comes with tests.
- Security issues: see SECURITY.md, never public issues.
