#!/usr/bin/env bash
# Verification rapide du projet : lint, tests unitaires, docstrings et sync Obsidian.
set -euo pipefail
cd "$(dirname "$0")/.."
uv run ruff check .
uv run pytest -q
python3 -I scripts/exploration/code_map.py --check
python3 -I scripts/sync_obsidian.py
