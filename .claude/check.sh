#!/usr/bin/env bash
# Verification rapide du projet : lint puis tests rapides (sous 2 minutes).
set -euo pipefail
cd "$(dirname "$0")/.."
uv run ruff check .
uv run pytest -q
