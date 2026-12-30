"""Tests de structure et de garde-fous pour le workflow GitHub Actions agent-run."""

import json
from pathlib import Path

import yaml

from agent.config import MAX_CALLS_PER_QUESTION
from agent.run import _parse_args

WORKFLOW_PATH = Path(".github/workflows/agent-run.yml")
VECTORS_HASH_FILES = (
    "hashFiles('data/corpus/pages.jsonl', 'data/questions.json', "
    "'rag/chunking.py', 'rag/config.py', 'rag/embeddings.py')"
)
LLM_HASH_FILES = (
    "hashFiles('agent/config.py', 'agent/graph.py', "
    "'data/corpus/pages.jsonl', 'data/questions.json')"
)


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow agent-run.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def _steps_by_name(workflow: dict) -> dict[str, dict]:
    """Indexe les pas du job agent-run par leur nom.

    Entrée : workflow (dict YAML chargé).
    Comment : parcourt jobs.agent-run.steps et associe chaque champ name au pas.
    Sortie : dictionnaire {nom_du_pas: dict_du_pas}.
    """
    steps = workflow["jobs"]["agent-run"]["steps"]
    return {step["name"]: step for step in steps if "name" in step}


def test_workflow_agent_run_entree_questions() -> None:
    """Vérifie l'entrée choice 'questions' et l'existence des fichiers sur disque."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    q_input = on_block["workflow_dispatch"]["inputs"]["questions"]

    assert q_input["type"] == "choice"
    assert q_input["default"] == "data/questions.json"
    assert q_input["options"] == [
        "data/questions.json",
        "data/questions-m3.json",
        "data/questions-barre.json",
    ]
    for option in q_input["options"]:
        assert Path(option).is_file(), f"Option introuvable sur disque : {option}"


def test_workflow_agent_run_passe_questions() -> None:
    """Vérifie que le pas d'exécution passe QUESTIONS via env sans interpolation."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Lancer l'agent LangGraph"]
    env = step["env"]
    run_script = step["run"]

    assert env["QUESTIONS"] == "${{ inputs.questions }}"
    for required_key in ("GEMINI_API_KEY", "MAX_CALLS", "DEADLINE_SECONDS", "LIMIT"):
        assert required_key in env
    assert '--questions "$QUESTIONS"' in run_script
    assert "inputs.questions" not in run_script


def test_workflow_agent_run_secret_limite() -> None:
    """Vérifie que GEMINI_API_KEY reste borné aux 2 pas autorisés, permissions et timeout."""
    wf = _load_workflow()
    assert wf["permissions"] == {"contents": "read"}
    assert wf["jobs"]["agent-run"]["timeout-minutes"] == 15

    allowed_steps = {
        "Exécuter les tests réels (run A)",
        "Lancer l'agent LangGraph",
    }
    for step in wf["jobs"]["agent-run"]["steps"]:
        step_name = step.get("name", "")
        serialized = yaml.safe_dump(step)
        if "secrets.GEMINI_API_KEY" in serialized:
            assert step_name in allowed_steps
            assert "GEMINI_API_KEY" in step.get("env", {})


def test_workflow_agent_run_caches_inchanges() -> None:
    """Vérifie que les 4 clés de cache vecteurs et LLM gardent les mêmes hashFiles."""
    wf = _load_workflow()
    steps = _steps_by_name(wf)

    for step_name in ("Restaurer le cache des vecteurs", "Enregistrer le cache des vecteurs"):
        assert VECTORS_HASH_FILES in steps[step_name]["with"]["key"]

    for step_name in ("Restaurer le cache LLM", "Enregistrer le cache LLM"):
        assert LLM_HASH_FILES in steps[step_name]["with"]["key"]


def test_budget_m3_sous_plafond_workflow() -> None:
    """Vérifie que les budgets max M2 et M3 restent sous le plafond max_calls du workflow."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    max_calls_default = int(on_block["workflow_dispatch"]["inputs"]["max_calls"]["default"])

    for q_path in (
        "data/questions.json",
        "data/questions-m3.json",
        "data/questions-barre.json",
    ):
        questions = json.loads(Path(q_path).read_text(encoding="utf-8"))
        assert len(questions) * MAX_CALLS_PER_QUESTION <= max_calls_default


def test_cli_agent_run_accepte_questions_m3() -> None:
    """Vérifie que _parse_args accepte --questions data/questions-m3.json."""
    args = _parse_args(["--questions", "data/questions-m3.json"])
    assert args.questions == Path("data/questions-m3.json")


def test_workflow_agent_run_politique() -> None:
    """Vérifie l'entrée choice 'politique', son défaut 'aucune', son passage par env et l'artefact."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    p_input = on_block["workflow_dispatch"]["inputs"]["politique"]

    assert p_input["type"] == "choice"
    assert p_input["default"] == "aucune"
    assert p_input["options"] == ["aucune", "evaluer-m5", "fusion", "fusion-2"]

    steps = _steps_by_name(wf)
    step = steps["Lancer l'agent LangGraph"]
    assert step["env"]["POLITIQUE"] == "${{ inputs.politique }}"
    assert '--politique "$POLITIQUE"' in step["run"]
    assert "inputs.politique" not in step["run"]

    upload = steps["Publier les résultats et traces"]
    assert "agent-run-results-m3-fusion-2" in upload["with"]["name"]
    assert "agent-run-results-m3-fusion" in upload["with"]["name"]
    assert "agent-run-results-m3-evaluer-m5" in upload["with"]["name"]


def test_workflow_agent_run_cache_llm_repli() -> None:
    """H5 : restore-keys du cache LLM contient le préfixe exact puis le repli llm-<os>-."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Restaurer le cache LLM"]
    restore_lines = [
        line.strip()
        for line in step["with"]["restore-keys"].splitlines()
        if line.strip()
    ]
    assert restore_lines == [
        f"llm-${{{{ runner.os }}}}-${{{{ {LLM_HASH_FILES} }}}}-",
        "llm-${{ runner.os }}-",
    ]
    assert (
        step["with"]["key"]
        == f"llm-${{{{ runner.os }}}}-${{{{ {LLM_HASH_FILES} }}}}-${{{{ github.run_id }}}}"
    )
