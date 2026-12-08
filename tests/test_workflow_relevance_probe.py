"""Tests de structure et de garde-fous pour le workflow GitHub Actions relevance-probe."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".github/workflows/relevance-probe.yml")
FASTEMBED_CACHE_KEY = "fastembed-${{ runner.os }}-${{ hashFiles('pyproject.toml', 'rag/config.py') }}"


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow relevance-probe.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_relevance_probe_guards() -> None:
    """Vérifie workflow_dispatch seul, absence de secrets, permissions, ordre pytest/CLI et artefact."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    assert list(on_block.keys()) == ["workflow_dispatch"]
    assert on_block["workflow_dispatch"] in (None, {})

    assert wf["permissions"] == {"contents": "read"}
    raw_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "secrets" not in raw_text

    job = wf["jobs"]["relevance-probe"]
    assert job["timeout-minutes"] == 15

    steps = job["steps"]
    pytest_idx = None
    cli_idx = None
    upload_idx = None
    cache_step = None
    sync_seen = False

    for idx, step in enumerate(steps):
        run_cmd = step.get("run", "")
        if "uv sync --group dev --group embed" in run_cmd:
            sync_seen = True
        if step.get("uses") == "actions/cache@v4":
            cache_step = step
        if "tests/test_real_relevance.py" in run_cmd:
            pytest_idx = idx
            assert step.get("env", {}).get("REAL_MODEL_TESTS") == "1"
        if "lab.relevance_probe" in run_cmd:
            cli_idx = idx
            assert "--out results/relevance/scores.json" in run_cmd
        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            upload_idx = idx
            assert "if" not in step
            assert step["with"]["name"] == "relevance-scores"
            assert step["with"]["path"] == "results/relevance/"

    assert sync_seen
    assert cache_step is not None
    assert cache_step["with"]["path"] == ".cache/fastembed"
    assert cache_step["with"]["key"] == FASTEMBED_CACHE_KEY
    assert pytest_idx is not None and cli_idx is not None and upload_idx is not None
    assert pytest_idx < cli_idx < upload_idx
