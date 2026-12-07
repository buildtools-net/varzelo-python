.PHONY: install install-dev install-django uninstall \
    mypy black black-check isort isort-check flake8 cov test \
    clean gpg-check \
    release-patch release-minor release-major \
    release-tag release-tag-dry release-check release-preview \
    release-clean release-build release-info release-status \
    cz-commit cz-changelog cz-bump

PYTHON ?= python
PIP = $(PYTHON) -m pip

# --------------------------------------------------
# Installation
# --------------------------------------------------

# Runtime installation: no Django dependency.
install:
	$(PIP) install .

# Development installation: SDK, Django and dev tools.
install-dev:
	$(PIP) install -e ".[django,dev]"

# Django integration only.
install-django:
	$(PIP) install -e ".[django]"

# Remove only this distribution.
uninstall:
	$(PIP) uninstall -y varzelo

# --------------------------------------------------
# Code quality
# --------------------------------------------------

mypy:
	$(PYTHON) -m mypy

black:
	$(PYTHON) -m black .

black-check:
	$(PYTHON) -m black --check .

isort:
	$(PYTHON) -m isort .

isort-check:
	$(PYTHON) -m isort --check-only .

flake8:
	$(PYTHON) -m flake8 varzelo

# --------------------------------------------------
# Tests and coverage
# --------------------------------------------------

cov:
	$(PYTHON) -m coverage erase
	$(PYTHON) -m coverage run --source=varzelo -m pytest -vv
	$(PYTHON) -m coverage report
	$(PYTHON) -m coverage html

test: mypy black-check isort-check flake8 cov

# --------------------------------------------------
# Maintenance
# --------------------------------------------------

clean: release-clean

release-clean:
	@echo "Cleaning generated files..."
	rm -rf build dist .pytest_cache .mypy_cache .ruff_cache \
	    .coverage coverage.xml htmlcov .eggs
	find . -type d -name '__pycache__' -prune -exec rm -rf {} +
	find . -type f -name '*.py[cod]' -delete
	find . -maxdepth 1 -type d -name '*.egg-info' -prune -exec rm -rf {} +
	@echo "Clean complete."

# --------------------------------------------------
# GPG
# --------------------------------------------------

gpg-check:
	./gpg-check.sh

# --------------------------------------------------
# Release preparation
# --------------------------------------------------

release-patch:
	./release.sh patch

release-minor:
	./release.sh minor

release-major:
	./release.sh major

# --------------------------------------------------
# Official signed tag
# Run only AFTER the release PR has merged into main.
# --------------------------------------------------

release-tag:
	./release-tag.sh

release-tag-dry:
	./release-tag.sh --dry-run

# --------------------------------------------------
# Version consistency
# --------------------------------------------------

release-check:
	@echo "Checking version consistency..."
	@PROJECT_VERSION=$$($(PYTHON) -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])'); \
	CZ_VERSION=$$($(PYTHON) -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["tool"]["commitizen"]["version"])'); \
	PACKAGE_VERSION=$$($(PYTHON) -c 'from varzelo._version import __version__; print(__version__)'); \
	printf "pyproject.toml:       %s\n" "$$PROJECT_VERSION"; \
	printf "Commitizen:           %s\n" "$$CZ_VERSION"; \
	printf "varzelo/_version.py:  %s\n" "$$PACKAGE_VERSION"; \
	if [ "$$PROJECT_VERSION" = "$$CZ_VERSION" ] && \
	   [ "$$PROJECT_VERSION" = "$$PACKAGE_VERSION" ]; then \
		echo "All versions are synchronized."; \
	else \
		echo "Version mismatch!"; \
		exit 1; \
	fi

# --------------------------------------------------
# Version preview
# --------------------------------------------------

release-preview:
	@if [ -z "$(INCREMENT)" ]; then \
		echo "Usage: make release-preview INCREMENT=patch|minor|major"; \
		exit 1; \
	fi
	cz bump --dry-run --increment "$(INCREMENT)"

# --------------------------------------------------
# Release information
# --------------------------------------------------

release-info:
	@PROJECT_VERSION=$$($(PYTHON) -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["project"]["version"])'); \
	CZ_VERSION=$$($(PYTHON) -c 'import tomllib; print(tomllib.load(open("pyproject.toml", "rb"))["tool"]["commitizen"]["version"])'); \
	PACKAGE_VERSION=$$($(PYTHON) -c 'from varzelo._version import __version__; print(__version__)'); \
	LATEST_TAG=$$(git describe --tags --abbrev=0 2>/dev/null || echo "none"); \
	printf "\nRelease information:\n"; \
	printf "Project version: %s\n" "$$PROJECT_VERSION"; \
	printf "Commitizen:      %s\n" "$$CZ_VERSION"; \
	printf "Package version: %s\n" "$$PACKAGE_VERSION"; \
	printf "Latest Git tag:  %s\n" "$$LATEST_TAG"; \
	if [ "$$LATEST_TAG" = "v$$PROJECT_VERSION" ]; then \
		echo "Repository version matches latest tag."; \
	else \
		echo "Current version does not match latest tag (normal before a release)."; \
	fi

release-status:
	@$(MAKE) --no-print-directory release-check
	@$(MAKE) --no-print-directory release-info

# --------------------------------------------------
# Local package build
# --------------------------------------------------

release-build: release-clean
	$(PYTHON) -m build
	$(PYTHON) -m twine check dist/*
	@echo "Build and distribution validation successful."

# --------------------------------------------------
# Commitizen helpers
# --------------------------------------------------

cz-commit:
	cz commit

cz-changelog:
	cz changelog

# Files-only bump: does not create an automatic Git tag or commit.
cz-bump:
	@if [ -z "$(INCREMENT)" ]; then \
		echo "Usage: make cz-bump INCREMENT=patch|minor|major"; \
		exit 1; \
	fi
	cz bump --version-files-only --changelog --increment "$(INCREMENT)"
