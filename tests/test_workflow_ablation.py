"""Tests de structure et de garde-fous pour le workflow GitHub Actions ablation-run."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from lab.ablation import (
    DEFAULT_CONTEXTS_PATH,
    DEFAULT_QUESTIONS_M3_PATH,
    build_variants,
    rebuild_segments,
)
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages

WORKFLOW_PATH = Path(".github/workflows/ablation-run.yml")
CACHE_KEY = (
    "ablation-llm-${{ runner.os }}-"
    "${{ hashFiles('lab/ablation.py', 'agent/config.py', 'agent/llm.py', "
    "'data/eval/m3-repondre-contexts.json', 'data/eval/m3-evaluer-contexts.json', "
    "'data/eval/m4-chunk-importance.json', 'data/eval/m5-relevance-scores.json', "
    "'data/corpus/pages.jsonl') }}"
    "-${{ github.run_id }}"
)
CACHE_RESTORE_KEYS = (
    "ablation-llm-${{ runner.os }}-"
    "${{ hashFiles('lab/ablation.py', 'agent/config.py', 'agent/llm.py', "
    "'data/eval/m3-repondre-contexts.json', 'data/eval/m3-evaluer-contexts.json', "
    "'data/eval/m4-chunk-importance.json', 'data/eval/m5-relevance-scores.json', "
    "'data/corpus/pages.jsonl') }}-\n"
    "ablation-llm-${{ runner.os }}-\n"
)


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow ablation-run.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def _steps_by_name(workflow: dict) -> dict[str, dict]:
    """Indexe les pas du job ablation-run par leur nom.

    Entrée : workflow (dict YAML chargé).
    Comment : parcourt jobs.ablation-run.steps et associe chaque champ name au pas.
    Sortie : dictionnaire {nom_du_pas: dict_du_pas}.
    """
    steps = workflow["jobs"]["ablation-run"]["steps"]
    return {step["name"]: step for step in steps if "name" in step}


def test_workflow_ablation_entrees() -> None:
    """Vérifie les entrées workflow_dispatch, leurs types, défauts et options exactes."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    inputs = on_block["workflow_dispatch"]["inputs"]

    assert inputs["niveaux"]["type"] == "choice"
    assert inputs["niveaux"]["default"] == "bruit,groupe"
    assert inputs["niveaux"]["options"] == [
        "bruit,groupe",
        "chunk",
        "bruit,groupe,chunk",
        "politique",
        "pertinence",
        "evaluer",
    ]

    assert inputs["max_calls"]["type"] == "string"
    assert inputs["max_calls"]["default"] == "120"

    assert inputs["deadline_seconds"]["type"] == "string"
    assert inputs["deadline_seconds"]["default"] == "780"

    assert inputs["require_zero_calls"]["type"] == "boolean"
    assert inputs["require_zero_calls"]["default"] is False


def test_workflow_ablation_secret_limite() -> None:
    """Vérifie permissions, timeout 15 et secret limité au seul pas Lancer l'ablation."""
    wf = _load_workflow()
    assert wf["permissions"] == {"contents": "read"}
    job = wf["jobs"]["ablation-run"]
    assert job["timeout-minutes"] == 15

    secret_steps = []
    for step in job["steps"]:
        serialized = yaml.safe_dump(step)
        if "secrets.GEMINI_API_KEY" in serialized:
            secret_steps.append(step)

    assert len(secret_steps) == 1
    assert secret_steps[0]["name"] == "Lancer l'ablation"
    assert secret_steps[0].get("env", {}).get("GEMINI_API_KEY") == "${{ secrets.GEMINI_API_KEY }}"


def test_workflow_ablation_passe_entrees_par_env() -> None:
    """Vérifie le passage des entrées par env sans interpolation inputs. dans run."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Lancer l'ablation"]
    env = step["env"]
    run_script = step["run"]

    assert env["NIVEAUX"] == "${{ inputs.niveaux }}"
    assert env["MAX_CALLS"] == "${{ inputs.max_calls }}"
    assert env["DEADLINE_SECONDS"] == "${{ inputs.deadline_seconds }}"

    assert '--niveaux "$NIVEAUX"' in run_script
    assert '--max-calls "$MAX_CALLS"' in run_script
    assert '--deadline-seconds "$DEADLINE_SECONDS"' in run_script
    assert "inputs." not in run_script


def test_workflow_ablation_cache_cumulatif() -> None:
    """Vérifie que restore et save partagent la même clé avec run_id et les restore-keys."""
    wf = _load_workflow()
    steps = _steps_by_name(wf)

    restore_with = steps["Restaurer le cache LLM ablation"]["with"]
    save_with = steps["Enregistrer le cache LLM ablation"]["with"]

    assert restore_with["path"] == ".cache/ablation-llm.json"
    assert save_with["path"] == ".cache/ablation-llm.json"
    assert "${{ github.run_id }}" in restore_with["key"]
    assert restore_with["key"] == save_with["key"]
    assert restore_with["key"] == CACHE_KEY
    assert restore_with["restore-keys"] == CACHE_RESTORE_KEYS


def test_workflow_ablation_code_3_accepte() -> None:
    """Vérifie que le pas de lancement accepte les codes 0 et 3 et échoue sinon."""
    wf = _load_workflow()
    run_script = _steps_by_name(wf)["Lancer l'ablation"]["run"]

    assert "ABLATION_EXIT_CODE=$rc" in run_script
    assert '"$rc" -eq 0' in run_script
    assert '"$rc" -eq 3' in run_script
    assert "exit 0" in run_script
    assert 'exit "$rc"' in run_script


def test_workflow_ablation_sans_embed() -> None:
    """Vérifie qu'aucun pas n'installe le groupe embed ni ne référence fastembed."""
    wf = _load_workflow()
    for step in wf["jobs"]["ablation-run"]["steps"]:
        serialized = yaml.safe_dump(step)
        assert "--group embed" not in serialized
        assert "fastembed" not in serialized


def test_workflow_ablation_defaut_max_calls_couvre_niveaux() -> None:
    """Vérifie que le défaut max_calls (120) couvre bruit+groupe et que chunk vaut 225."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    default_max_calls = int(on_block["workflow_dispatch"]["inputs"]["max_calls"]["default"])

    contexts = json.loads(DEFAULT_CONTEXTS_PATH.read_text(encoding="utf-8"))
    questions = json.loads(DEFAULT_QUESTIONS_M3_PATH.read_text(encoding="utf-8"))
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    counts = {"bruit": 0, "groupe": 0, "chunk": 0}
    for q in questions:
        qid = str(q["id"])
        segs = rebuild_segments(contexts["questions"][qid], chunks_by_id)
        for variant in build_variants(qid, segs):
            counts[variant["niveau"]] += 1

    assert default_max_calls == counts["bruit"] + counts["groupe"]
    assert default_max_calls == 120
    assert counts["chunk"] == 225


def test_workflow_ablation_pertinence() -> None:
    """Vérifie que l'option pertinence est proposée et que m5-relevance-scores.json est dans les 3 hashFiles."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    options = on_block["workflow_dispatch"]["inputs"]["niveaux"]["options"]
    assert "pertinence" in options

    steps = _steps_by_name(wf)
    restore_with = steps["Restaurer le cache LLM ablation"]["with"]
    save_with = steps["Enregistrer le cache LLM ablation"]["with"]
    assert "'data/eval/m5-relevance-scores.json'" in restore_with["key"]
    assert "'data/eval/m5-relevance-scores.json'" in restore_with["restore-keys"]
    assert "'data/eval/m5-relevance-scores.json'" in save_with["key"]


def test_workflow_ablation_evaluer() -> None:
    """Vérifie que l'option evaluer est proposée et que m3-evaluer-contexts.json est dans les 3 hashFiles."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    options = on_block["workflow_dispatch"]["inputs"]["niveaux"]["options"]
    assert "evaluer" in options

    steps = _steps_by_name(wf)
    restore_with = steps["Restaurer le cache LLM ablation"]["with"]
    save_with = steps["Enregistrer le cache LLM ablation"]["with"]
    assert "'data/eval/m3-evaluer-contexts.json'" in restore_with["key"]
    assert "'data/eval/m3-evaluer-contexts.json'" in restore_with["restore-keys"]
    assert "'data/eval/m3-evaluer-contexts.json'" in save_with["key"]
