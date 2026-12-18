"""Tests de structure et de garde-fous pour le workflow GitHub Actions langfuse-export."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".github/workflows/langfuse-export.yml")

EXPECTED_RUNS = [
    ("48791250354", "agent-run-results-m3"),
    ("48514512376", "agent-run-results-m3-evaluer-m5"),
    ("49628970257", "agent-run-results-m3"),
    ("49625494974", "agent-run-results-m3-fusion"),
    ("49840083262", "agent-run-results-m3-fusion-2"),
]


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow langfuse-export.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def test_workflow_langfuse_export() -> None:
    """Vérifie workflow_dispatch, permissions, secrets bornés, téléchargements et sans cache."""
    raw_text = WORKFLOW_PATH.read_text(encoding="utf-8")
    assert "actions/cache" not in raw_text

    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    assert list(on_block.keys()) == ["workflow_dispatch"]
    inputs = on_block["workflow_dispatch"]["inputs"]
    assert inputs["envoyer"]["type"] == "boolean"
    assert inputs["envoyer"]["default"] is False

    assert wf["permissions"] == {"contents": "read", "actions": "read"}

    job = wf["jobs"]["langfuse-export"]
    assert job["timeout-minutes"] == 15

    steps = job["steps"]
    sync_seen = False
    download_step = None
    test_step = None
    export_step = None
    upload_step = None

    for step in steps:
        run_cmd = step.get("run", "")
        assert "inputs." not in run_cmd
        serialized = yaml.safe_dump(step)

        if "uv sync" in run_cmd and "--group obs" in run_cmd:
            sync_seen = True
        if step.get("name") == "Télécharger les artefacts":
            download_step = step
        elif "GH_TOKEN" in serialized:
            raise AssertionError(f"GH_TOKEN trouvé hors téléchargement : {step.get('name')}")

        if "pytest tests/test_langfuse_export.py" in run_cmd:
            test_step = step
        if "lab.langfuse_export" in run_cmd:
            export_step = step
        elif "secrets." in serialized:
            raise AssertionError(f"Secret trouvé hors du pas d'export : {step.get('name')}")

        if str(step.get("uses", "")).startswith("actions/upload-artifact"):
            upload_step = step

    assert sync_seen
    assert download_step is not None
    assert download_step.get("env", {}).get("GH_TOKEN") == "${{ github.token }}"
    dl_run = download_step["run"]
    for run_id, artefact in EXPECTED_RUNS:
        assert f"{run_id} -n {artefact}" in dl_run

    assert test_step is not None
    assert test_step.get("env", {}).get("LANGFUSE_EXPORT_DIR") == "artefacts"

    assert export_step is not None
    export_env = export_step.get("env", {})
    assert export_env.get("ENVOYER") == "${{ inputs.envoyer }}"
    assert export_env.get("LANGFUSE_PUBLIC_KEY") == "${{ secrets.LANGFUSE_PUBLIC_KEY }}"
    assert export_env.get("LANGFUSE_SECRET_KEY") == "${{ secrets.LANGFUSE_SECRET_KEY }}"
    assert export_env.get("LANGFUSE_BASE_URL") == "https://cloud.langfuse.com"
    assert '"$ENVOYER" = "true"' in export_step["run"]

    assert upload_step is not None
    assert upload_step.get("if") == "always()"
    assert upload_step["with"]["name"] == "langfuse-export"
    assert upload_step["with"]["path"] == "results/langfuse-export/"
