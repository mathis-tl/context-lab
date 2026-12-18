"""Tests de structure et de garde-fous pour le workflow GitHub Actions langfuse-probe."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".github/workflows/langfuse-probe.yml")


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow langfuse-probe.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_langfuse_probe() -> None:
    """Vérifie workflow_dispatch seul, secrets bornés, --group obs, artefact et aucun cache."""
    raw_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "actions/cache" not in raw_text

    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    assert list(on_block.keys()) == ["workflow_dispatch"]
    assert on_block["workflow_dispatch"] in (None, {})
    assert wf["permissions"] == {"contents": "read"}

    job = wf["jobs"]["langfuse-probe"]
    assert job["timeout-minutes"] == 10

    steps = job["steps"]
    sync_seen = False
    probe_step = None
    upload_step = None

    for step in steps:
        run_cmd = step.get("run", "")
        serialized = yaml.safe_dump(step)
        if "uv sync" in run_cmd and "--group obs" in run_cmd:
            sync_seen = True
        if "lab.langfuse_probe" in run_cmd:
            probe_step = step
        elif "secrets." in serialized:
            raise AssertionError(f"Secret trouvé hors du pas de sonde : {step.get('name')}")
        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            upload_step = step

    assert sync_seen
    assert probe_step is not None
    env = probe_step.get("env", {})
    assert env.get("LANGFUSE_PUBLIC_KEY") == "${{ secrets.LANGFUSE_PUBLIC_KEY }}"
    assert env.get("LANGFUSE_SECRET_KEY") == "${{ secrets.LANGFUSE_SECRET_KEY }}"
    assert env.get("LANGFUSE_BASE_URL") == "https://cloud.langfuse.com"

    assert upload_step is not None
    assert upload_step.get("if") == "always()"
    assert upload_step["with"]["name"] == "langfuse-probe"
    assert upload_step["with"]["path"] == "results/langfuse-probe/"
