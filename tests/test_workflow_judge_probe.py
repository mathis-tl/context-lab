"""Tests de structure et de garde-fous pour le workflow GitHub Actions judge-probe."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import yaml

WORKFLOW_PATH = Path(".github/workflows/judge-probe.yml")
CACHE_KEY = (
    "judge-${{ runner.os }}-${{ matrix.model }}-"
    "${{ hashFiles('lab/judge_probe.py', 'data/eval/m2-answers.jsonl', 'data/questions.json') }}"
    "-${{ github.run_id }}"
)
CACHE_RESTORE_KEYS = (
    "judge-${{ runner.os }}-${{ matrix.model }}-"
    "${{ hashFiles('lab/judge_probe.py', 'data/eval/m2-answers.jsonl', 'data/questions.json') }}-\n"
    "judge-${{ runner.os }}-${{ matrix.model }}-\n"
)


def _load_workflow() -> dict:
    """Charge le fichier YAML du workflow judge-probe.

    Entrée : aucune (lit WORKFLOW_PATH).
    Comment : utilise yaml.safe_load ; PyYAML 1.1 lit la clé 'on:' comme True.
    Sortie : dictionnaire représentant le workflow.
    """
    return yaml.safe_load(WORKFLOW_PATH.read_text(encoding="utf-8"))


def _steps_by_name(workflow: dict) -> dict[str, dict]:
    """Indexe les pas du job judge-probe par leur nom.

    Entrée : workflow (dict YAML chargé).
    Comment : parcourt jobs.judge-probe.steps et associe chaque champ name au pas.
    Sortie : dictionnaire {nom_du_pas: dict_du_pas}.
    """
    steps = workflow["jobs"]["judge-probe"]["steps"]
    return {step["name"]: step for step in steps if "name" in step}


def test_workflow_judge_probe_entree_jeu() -> None:
    """Vérifie l'entrée choice 'jeu', son défaut 'm2' et ses options exactes."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    jeu_input = on_block["workflow_dispatch"]["inputs"]["jeu"]

    assert jeu_input["type"] == "choice"
    assert jeu_input["default"] == "m2"
    assert jeu_input["options"] == ["m2", "m3", "m5d", "m5d-ref", "m5e", "m5e-ref", "m5e2"]


def test_workflow_judge_probe_passe_jeu() -> None:
    """Vérifie que le pas de sonde passe QUESTIONS et ANSWERS via env sans interpolation."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Lancer la sonde du juge"]
    env = step["env"]
    run_script = step["run"]

    assert (
        env["QUESTIONS"]
        == "${{ inputs.jeu == 'm2' && 'data/questions.json' || 'data/questions-m3.json' }}"
    )
    assert (
        env["ANSWERS"]
        == "${{ format('data/eval/{0}-answers.jsonl', inputs.jeu) }}"
    )
    assert '--questions "$QUESTIONS"' in run_script
    assert '--answers "$ANSWERS"' in run_script
    assert "inputs." not in run_script


def test_workflow_judge_probe_artefact_m5d() -> None:
    """Vérifie le nom d'artefact et l'existence des fichiers de réponses par jeu."""
    wf = _load_workflow()
    step = _steps_by_name(wf)["Publier les résultats de la sonde"]
    expected_name = (
        "${{ inputs.jeu == 'm2' && format('judge-probe-{0}', matrix.model)"
        " || format('judge-probe-{0}-{1}', inputs.jeu, matrix.model) }}"
    )
    assert step["with"]["name"] == expected_name

    on_block = wf.get("on", wf.get(True))
    for jeu in on_block["workflow_dispatch"]["inputs"]["jeu"]["options"]:
        assert Path(f"data/eval/{jeu}-answers.jsonl").is_file()


def test_m5d_answers_fige() -> None:
    """Vérifie l'intégrité du snapshot data/eval/m5d-answers.jsonl (sha256, 30 qid, non vide)."""
    answers_path = Path("data/eval/m5d-answers.jsonl")
    digest = hashlib.sha256(answers_path.read_bytes()).hexdigest()
    assert digest == "b0390e5e35a8cd05374817f742c4fbe2920d67e95b281ae0d0bbaad996ad9029"

    lines = [line for line in answers_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 30
    rows = [json.loads(line) for line in lines]

    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert {row["qid"] for row in rows} == {q["id"] for q in questions_m3}
    assert all(isinstance(row.get("reponse"), str) and row["reponse"].strip() for row in rows)


def test_m5d_ref_answers_fige() -> None:
    """Vérifie l'intégrité du snapshot data/eval/m5d-ref-answers.jsonl (sha256, 30 qid, non vide)."""
    answers_path = Path("data/eval/m5d-ref-answers.jsonl")
    digest = hashlib.sha256(answers_path.read_bytes()).hexdigest()
    assert digest == "1ced71efb2d1aebe31d111aebb04c9112920d90a083246f7979feb4c384525d7"

    lines = [line for line in answers_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 30
    rows = [json.loads(line) for line in lines]

    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert {row["qid"] for row in rows} == {q["id"] for q in questions_m3}
    assert all(isinstance(row.get("reponse"), str) and row["reponse"].strip() for row in rows)


def _verifier_answers_fige(answers_path: Path, expected_sha256: str) -> None:
    """Vérifie l'intégrité d'un snapshot answers.jsonl M3 (sha256, 30 qid, réponses non vides).

    Entrée : answers_path (Path du fichier JSONL), expected_sha256 (empreinte hexadécimale attendue).
    Comment : contrôle le sha256 brut, compte 30 lignes non vides, compare les qid à questions-m3.json et vérifie chaque réponse.
    Sortie : aucune (lève AssertionError si un contrôle échoue).
    """
    digest = hashlib.sha256(answers_path.read_bytes()).hexdigest()
    assert digest == expected_sha256

    lines = [line for line in answers_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 30
    rows = [json.loads(line) for line in lines]

    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert {row["qid"] for row in rows} == {q["id"] for q in questions_m3}
    assert all(isinstance(row.get("reponse"), str) and row["reponse"].strip() for row in rows)


def test_m5e_answers_fige() -> None:
    """Vérifie l'intégrité du snapshot data/eval/m5e-answers.jsonl (sha256, 30 qid, non vide)."""
    _verifier_answers_fige(
        Path("data/eval/m5e-answers.jsonl"),
        "68b6c1bd36732643044bb063d147e7587da9c1f1c09046a39873f5f70c3a9cdf",
    )


def test_m5e_ref_answers_fige() -> None:
    """Vérifie l'intégrité du snapshot data/eval/m5e-ref-answers.jsonl (sha256, 30 qid, non vide)."""
    _verifier_answers_fige(
        Path("data/eval/m5e-ref-answers.jsonl"),
        "a92590e51f5fadcff5b567f2153443476480fb8c2d16e1082b3465c82cc235ca",
    )


def test_m5e2_answers_fige() -> None:
    """Vérifie l'intégrité du snapshot data/eval/m5e2-answers.jsonl (sha256, 30 qid, non vide)."""
    _verifier_answers_fige(
        Path("data/eval/m5e2-answers.jsonl"),
        "ead5e11063a1ba4e2d419194345808399f46f011ec7ff46983feeb268153ae04",
    )


def _charger_notes_figees(
    notes_path: Path, expected_sha256: str, expected_qids: set[str]
) -> dict[str, str]:
    """Vérifie l'intégrité d'un fichier de notes figées M5e et indexe les notes par qid.

    Entrée : notes_path (Path du JSONL) ; expected_sha256 (str hexadécimal) ;
    expected_qids (set[str] des identifiants attendus).
    Comment : contrôle le sha256 brut, compte 30 lignes non vides, vérifie les qid et
    s'assure que chaque note appartient au barème {"juste", "partiel", "faux"}.
    Sortie : dict[str, str] associant chaque qid à sa note.
    """
    digest = hashlib.sha256(notes_path.read_bytes()).hexdigest()
    assert digest == expected_sha256

    lines = [line for line in notes_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(lines) == 30
    rows = [json.loads(line) for line in lines]

    assert {row["qid"] for row in rows} == expected_qids
    valid_notes = {"juste", "partiel", "faux"}
    assert all(row.get("note") in valid_notes for row in rows)
    return {str(row["qid"]): str(row["note"]) for row in rows}


def test_m5e_notes_figees() -> None:
    """H1 : vérifie l'intégrité des 60 notes figées M5e et les écarts appariés vs aucune."""
    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    qids_ordered = [str(q["id"]) for q in questions_m3]
    expected_qids = set(qids_ordered)

    notes_fusion = _charger_notes_figees(
        Path("data/eval/judge-m5e-notes.jsonl"),
        "6b25053a2733ec9db2b67a68cad1385837370eda2045f4949cb9c665d48b7c0a",
        expected_qids,
    )
    notes_ref = _charger_notes_figees(
        Path("data/eval/judge-m5e-ref-notes.jsonl"),
        "94c77c693cbf66bee8e82688271bec3ceef90d295ec5bbbb095206a1e245f284",
        expected_qids,
    )

    bareme = {"faux": 0, "partiel": 1, "juste": 2}
    identiques = [qid for qid in qids_ordered if notes_fusion[qid] == notes_ref[qid]]
    baisses = [qid for qid in qids_ordered if bareme[notes_fusion[qid]] < bareme[notes_ref[qid]]]
    hausses = [qid for qid in qids_ordered if bareme[notes_fusion[qid]] > bareme[notes_ref[qid]]]

    assert len(identiques) == 25
    assert baisses == ["m16", "m19", "m20", "m25"]
    assert hausses == ["m07"]


def test_m5e2_notes_figees() -> None:
    """H1 : vérifie l'intégrité des 30 notes figées M5e2 et les écarts appariés vs aucune."""
    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    qids_ordered = [str(q["id"]) for q in questions_m3]
    expected_qids = set(qids_ordered)

    notes_fusion2 = _charger_notes_figees(
        Path("data/eval/judge-m5e2-notes.jsonl"),
        "960b13f044d3ea35331f55ab7d7e521643a1d5496265330bef6e014008d7220c",
        expected_qids,
    )
    notes_ref = _charger_notes_figees(
        Path("data/eval/judge-m5e-ref-notes.jsonl"),
        "94c77c693cbf66bee8e82688271bec3ceef90d295ec5bbbb095206a1e245f284",
        expected_qids,
    )

    bareme = {"faux": 0, "partiel": 1, "juste": 2}
    identiques = [qid for qid in qids_ordered if notes_fusion2[qid] == notes_ref[qid]]
    baisses = [qid for qid in qids_ordered if bareme[notes_fusion2[qid]] < bareme[notes_ref[qid]]]
    hausses = [qid for qid in qids_ordered if bareme[notes_fusion2[qid]] > bareme[notes_ref[qid]]]

    assert len(identiques) == 28
    assert baisses == ["m25"]
    assert hausses == ["m07"]

    moyenne_fusion2 = sum(bareme[notes_fusion2[qid]] for qid in qids_ordered) / len(qids_ordered)
    moyenne_ref = sum(bareme[notes_ref[qid]] for qid in qids_ordered) / len(qids_ordered)
    assert abs(moyenne_fusion2 - 1.4) < 1e-9
    assert abs(moyenne_ref - 1.4) < 1e-9
    assert abs(moyenne_fusion2 - moyenne_ref) < 1e-9


def test_workflow_judge_probe_secret_limite() -> None:
    """Vérifie que secrets.GEMINI_API_KEY reste limité à l'env du pas d'exécution."""
    wf = _load_workflow()
    for step in wf["jobs"]["judge-probe"]["steps"]:
        step_name = step.get("name", "")
        serialized = yaml.safe_dump(step)
        if "secrets.GEMINI_API_KEY" in serialized:
            assert step_name == "Lancer la sonde du juge"
            assert step.get("env", {}).get("GEMINI_API_KEY") == "${{ secrets.GEMINI_API_KEY }}"


def test_workflow_judge_probe_caches_inchanges() -> None:
    """Vérifie que les clés et restore-keys des deux pas de cache restent inchangées."""
    wf = _load_workflow()
    steps = _steps_by_name(wf)

    restore_with = steps["Restaurer le cache du juge"]["with"]
    assert restore_with["key"] == CACHE_KEY
    assert restore_with["restore-keys"] == CACHE_RESTORE_KEYS

    save_with = steps["Enregistrer le cache du juge"]["with"]
    assert save_with["key"] == CACHE_KEY


def test_workflow_judge_probe_budget_m3_sous_plafond() -> None:
    """Vérifie que le nombre de questions M3 (30) est <= au défaut max_calls du workflow."""
    wf = _load_workflow()
    on_block = wf.get("on", wf.get(True))
    max_calls_default = int(on_block["workflow_dispatch"]["inputs"]["max_calls"]["default"])

    questions_m3 = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert len(questions_m3) == 30
    assert len(questions_m3) <= max_calls_default
