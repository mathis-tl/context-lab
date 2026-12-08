"""Tests de structure et de garde-fous pour le workflow GitHub Actions ablation-judge."""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from lab.ablation import DEFAULT_QUESTIONS_M3_PATH
from lab.ablation_judge import DEFAULT_M4_ANSWERS_PATH, build_judge_prompt

WORKFLOW_PATH = Path(".github/workflows/ablation-judge.yml")
CACHE_KEY = (
    "judge-m4-${{ runner.os }}-"
    "${{ hashFiles('lab/ablation_judge.py', 'lab/judge_probe.py', 'data/questions-m3.json') }}"
    "-${{ hashFiles(inputs.answers) }}-${{ github.run_id }}"
)
CACHE_RESTORE_KEYS = (
    "judge-m4-${{ runner.os }}-"
    "${{ hashFiles('lab/ablation_judge.py', 'lab/judge_probe.py', 'data/questions-m3.json') }}"
    "-${{ hashFiles(inputs.answers) }}-\n"
    "judge-m4-${{ runner.os }}-\n"
)


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow ablation-judge."""
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def _steps_by_name(workflow: dict) -> dict[str, dict]:
    """Indexe les pas du job ablation-judge par leur nom."""
    steps = workflow["jobs"]["ablation-judge"]["steps"]
    return {step["name"]: step for step in steps if "name" in step}


def test_workflow_ablation_judge_entrees() -> None:
    """Vérifie les entrées workflow_dispatch, leurs types et défauts exacts."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    inputs = on_block["workflow_dispatch"]["inputs"]

    assert inputs["max_calls"]["type"] == "string"
    assert inputs["max_calls"]["default"] == "314"

    assert inputs["deadline_seconds"]["type"] == "string"
    assert inputs["deadline_seconds"]["default"] == "660"

    assert inputs["require_zero_calls"]["type"] == "boolean"
    assert inputs["require_zero_calls"]["default"] is False


def test_workflow_ablation_judge_secret_limite() -> None:
    """Vérifie permissions, timeout 15 et secret limité au seul pas Lancer le juge."""
    wf = _load_workflow()
    assert wf["permissions"] == {"contents": "read"}
    job = wf["jobs"]["ablation-judge"]
    assert job["timeout-minutes"] == 15

    secret_steps = []
    for step in job["steps"]:
        serialized = yaml.safe_dump(step)
        if "secrets.GEMINI_API_KEY" in serialized:
            secret_steps.append(step)

    assert len(secret_steps) == 1
    assert secret_steps[0]["name"] == "Lancer le juge"
    assert secret_steps[0].get("env", {}).get("GEMINI_API_KEY") == "${{ secrets.GEMINI_API_KEY }}"


def test_workflow_ablation_judge_passe_entrees_par_env() -> None:
    """Vérifie le passage des entrées par env sans interpolation inputs. dans run."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Lancer le juge"]
    env = step["env"]
    run_script = step["run"]

    assert env["MAX_CALLS"] == "${{ inputs.max_calls }}"
    assert env["DEADLINE_SECONDS"] == "${{ inputs.deadline_seconds }}"
    assert env["ANSWERS"] == "${{ inputs.answers }}"

    assert '--max-calls "$MAX_CALLS"' in run_script
    assert '--deadline-seconds "$DEADLINE_SECONDS"' in run_script
    assert '--answers "$ANSWERS"' in run_script
    assert "--out results/ablation-judge" in run_script
    assert "--cache .cache/judge-m4.json" in run_script
    assert "inputs." not in run_script


def test_workflow_ablation_judge_cache_cumulatif() -> None:
    """Vérifie que restore et save partagent la même clé avec run_id et les restore-keys exactes."""
    wf = _load_workflow()
    steps = _steps_by_name(wf)

    restore_with = steps["Restaurer le cache juge M4"]["with"]
    save_step = steps["Enregistrer le cache juge M4"]
    save_with = save_step["with"]

    assert restore_with["path"] == ".cache/judge-m4.json"
    assert save_with["path"] == ".cache/judge-m4.json"
    assert "${{ github.run_id }}" in restore_with["key"]
    assert restore_with["key"] == save_with["key"]
    assert restore_with["key"] == CACHE_KEY
    assert restore_with["restore-keys"] == CACHE_RESTORE_KEYS
    assert save_step["if"] == "${{ always() }}"


def test_workflow_ablation_judge_code_3_accepte() -> None:
    """Vérifie que le pas Lancer le juge accepte les codes 0 et 3 et échoue sinon."""
    wf = _load_workflow()
    run_script = _steps_by_name(wf)["Lancer le juge"]["run"]

    assert "JUDGE_EXIT_CODE=$rc" in run_script
    assert '"$rc" -eq 0' in run_script
    assert '"$rc" -eq 3' in run_script
    assert "exit 0" in run_script
    assert 'exit "$rc"' in run_script


def test_workflow_ablation_judge_sans_embed() -> None:
    """Vérifie qu'aucun pas n'installe le groupe embed ni ne référence fastembed."""
    wf = _load_workflow()
    for step in wf["jobs"]["ablation-judge"]["steps"]:
        serialized = yaml.safe_dump(step)
        assert "--group embed" not in serialized
        assert "fastembed" not in serialized


def test_workflow_ablation_judge_defaut_max_calls_couvre_les_prompts() -> None:
    """Vérifie que le défaut max_calls >= nombre de prompts juge distincts (314), sinon check_llm_budget refuse le 1er lancement."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    default_max_calls = int(on_block["workflow_dispatch"]["inputs"]["max_calls"]["default"])

    questions = {
        str(q["id"]): q
        for q in json.loads(DEFAULT_QUESTIONS_M3_PATH.read_text(encoding="utf-8"))
    }
    rows = [
        json.loads(line)
        for line in DEFAULT_M4_ANSWERS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    distinct_prompts = {
        build_judge_prompt(questions[str(row["qid"])], str(row["reponse"]))
        for row in rows
    }

    assert len(distinct_prompts) == 314
    assert default_max_calls >= len(distinct_prompts)


def test_workflow_judge_answers_input_hashed() -> None:
    """H6 : l'entrée answers existe, est passée par env à --answers, et hashFiles(inputs.answers) figure dans les 3 clés."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    inputs = on_block["workflow_dispatch"]["inputs"]

    assert "answers" in inputs
    assert inputs["answers"]["type"] == "string"
    assert inputs["answers"]["default"] == "data/eval/m4-ablation-answers.jsonl"

    steps = _steps_by_name(wf)
    restore_with = steps["Restaurer le cache juge M4"]["with"]
    save_with = steps["Enregistrer le cache juge M4"]["with"]
    restore_first_line = restore_with["restore-keys"].splitlines()[0]

    for key_expr in (restore_with["key"], restore_first_line, save_with["key"]):
        assert "hashFiles(inputs.answers)" in key_expr
        assert "data/eval/m4-ablation-answers.jsonl" not in key_expr

    judge_step = steps["Lancer le juge"]
    assert judge_step["env"]["ANSWERS"] == "${{ inputs.answers }}"
    assert '--answers "$ANSWERS"' in judge_step["run"]
