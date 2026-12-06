"""Tests unitaires et d'intégration du rapport d'importance par chunk M4c2."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from lab.ablation_report import (
    DEFAULT_ANSWERS_PATH,
    DEFAULT_M3_NOTES_PATH,
    DEFAULT_NOTES_PATH,
    DEFAULT_OUT_PATH,
    DEFAULT_QUESTIONS_PATH,
    compute_chunk_importance,
    main,
)


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """Écrit une liste de dictionnaires au format JSONL."""
    content = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    path.write_text(content + ("\n" if rows else ""), encoding="utf-8")


def _write_synthetic_dataset(
    tmp_path: Path,
) -> tuple[Path, Path, Path, Path]:
    """Construit un jeu synthétique à 2 questions (q1 stable, q2 instable)."""
    questions = [
        {
            "id": "q1",
            "question": "Question stable ?",
            "distractor": {"chunk_id": "c-dist", "score": 0.2},
        },
        {
            "id": "q2",
            "question": "Question instable ?",
        },
    ]
    m3_notes = [
        {"qid": "q1", "note": "partiel"},
        {"qid": "q2", "note": "juste"},
    ]
    answers = [
        {"qid": "q1", "variante": "rep-1", "niveau": "bruit", "retires": [], "tokens_est": 500},
        {"qid": "q1", "variante": "rep-2", "niveau": "bruit", "retires": [], "tokens_est": 500},
        {
            "qid": "q1",
            "variante": "sans-chunks",
            "niveau": "groupe",
            "retires": ["chunk-c-utile", "chunk-c-neutre", "chunk-c-genant", "chunk-c-dist"],
            "tokens_est": 100,
        },
        {
            "qid": "q1",
            "variante": "sans-historique",
            "niveau": "groupe",
            "retires": ["historique"],
            "tokens_est": 450,
        },
        {
            "qid": "q1",
            "variante": "sans-chunk-c-utile",
            "niveau": "chunk",
            "retires": ["chunk-c-utile"],
            "tokens_est": 400,
        },
        {
            "qid": "q1",
            "variante": "sans-chunk-c-neutre",
            "niveau": "chunk",
            "retires": ["chunk-c-neutre"],
            "tokens_est": 380,
        },
        {
            "qid": "q1",
            "variante": "sans-chunk-c-genant",
            "niveau": "chunk",
            "retires": ["chunk-c-genant"],
            "tokens_est": 410,
        },
        {
            "qid": "q1",
            "variante": "sans-chunk-c-dist",
            "niveau": "chunk",
            "retires": ["chunk-c-dist"],
            "tokens_est": 430,
        },
        {"qid": "q2", "variante": "rep-1", "niveau": "bruit", "retires": [], "tokens_est": 600},
        {"qid": "q2", "variante": "rep-2", "niveau": "bruit", "retires": [], "tokens_est": 600},
        {
            "qid": "q2",
            "variante": "sans-chunks",
            "niveau": "groupe",
            "retires": ["chunk-c-utile"],
            "tokens_est": 200,
        },
        {
            "qid": "q2",
            "variante": "sans-historique",
            "niveau": "groupe",
            "retires": ["historique"],
            "tokens_est": 550,
        },
        {
            "qid": "q2",
            "variante": "sans-chunk-c-utile",
            "niveau": "chunk",
            "retires": ["chunk-c-utile"],
            "tokens_est": 499,
        },
    ]
    notes = [
        {"qid": "q1", "variante": "rep-1", "niveau": "bruit", "note": "partiel"},
        {"qid": "q1", "variante": "rep-2", "niveau": "bruit", "note": "partiel"},
        {"qid": "q1", "variante": "sans-chunks", "niveau": "groupe", "note": "faux"},
        {"qid": "q1", "variante": "sans-historique", "niveau": "groupe", "note": "partiel"},
        {"qid": "q1", "variante": "sans-chunk-c-utile", "niveau": "chunk", "note": "faux"},
        {"qid": "q1", "variante": "sans-chunk-c-neutre", "niveau": "chunk", "note": "partiel"},
        {"qid": "q1", "variante": "sans-chunk-c-genant", "niveau": "chunk", "note": "juste"},
        {"qid": "q1", "variante": "sans-chunk-c-dist", "niveau": "chunk", "note": "faux"},
        {"qid": "q2", "variante": "rep-1", "niveau": "bruit", "note": "partiel"},
        {"qid": "q2", "variante": "rep-2", "niveau": "bruit", "note": "juste"},
        {"qid": "q2", "variante": "sans-chunks", "niveau": "groupe", "note": "faux"},
        {"qid": "q2", "variante": "sans-historique", "niveau": "groupe", "note": "juste"},
        {"qid": "q2", "variante": "sans-chunk-c-utile", "niveau": "chunk", "note": "faux"},
    ]

    questions_path = tmp_path / "questions.json"
    m3_notes_path = tmp_path / "m3-notes.jsonl"
    answers_path = tmp_path / "answers.jsonl"
    notes_path = tmp_path / "notes.jsonl"

    questions_path.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    _write_jsonl(m3_notes_path, m3_notes)
    _write_jsonl(answers_path, answers)
    _write_jsonl(notes_path, notes)
    return notes_path, answers_path, m3_notes_path, questions_path


def test_ablation_report_statuts_sur_donnees_synthetiques(tmp_path: Path) -> None:
    """Couvre utile, neutre, genant et non_concluant sur 2 questions synthétiques."""
    notes_path, answers_path, m3_notes_path, questions_path = _write_synthetic_dataset(tmp_path)

    report = compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)

    assert list(report["questions"]) == ["q1", "q2"]
    q1 = report["questions"]["q1"]
    assert q1["reference"] == "partiel"
    assert q1["stable"] is True
    assert q1["rep_1"] == "partiel"
    assert q1["rep_2"] == "partiel"
    assert q1["sans_chunks"] == "faux"
    assert q1["sans_historique"] == "partiel"
    assert q1["chunks"] == [
        {"chunk_id": "c-utile", "delta": -1, "statut": "utile", "tokens": 100, "distracteur": False},
        {"chunk_id": "c-neutre", "delta": 0, "statut": "neutre", "tokens": 120, "distracteur": False},
        {"chunk_id": "c-genant", "delta": 1, "statut": "genant", "tokens": 90, "distracteur": False},
        {"chunk_id": "c-dist", "delta": -1, "statut": "utile", "tokens": 70, "distracteur": True},
    ]

    q2 = report["questions"]["q2"]
    assert q2["stable"] is False
    assert q2["chunks"] == [
        {
            "chunk_id": "c-utile",
            "delta": -2,
            "statut": "non_concluant",
            "tokens": 101,
            "distracteur": False,
        }
    ]

    assert list(report["chunks"]) == ["c-dist", "c-genant", "c-neutre", "c-utile"]
    assert report["chunks"]["c-utile"] == {
        "occurrences": 2,
        "utile": 1,
        "neutre": 0,
        "genant": 0,
        "non_concluant": 1,
        "tokens": 101,
    }
    assert report["bruit"] == {
        "questions_instables": ["q2"],
        "rep_vs_m3": {"baisse": 1, "egal": 3, "hausse": 0},
        "hausses_chunk_stables": 1,
        "baisses_distracteurs_stables": 1,
        "retraits_chunk_stables": 4,
        "taux_changement_aleatoire_estime": 0.5,
    }
    assert report["resume"] == {
        "chunk_stables": {"utile": 2, "neutre": 1, "genant": 1},
        "chunk_toutes": {"baisse": 3, "egal": 1, "hausse": 1},
        "groupe_stables": {
            "sans-chunks": {"baisse": 1, "egal": 0, "hausse": 0},
            "sans-historique": {"baisse": 0, "egal": 1, "hausse": 0},
        },
        "distracteurs": {
            "stable_baisse": 1,
            "stable_egal": 0,
            "stable_hausse": 0,
            "instable_baisse": 0,
            "instable_egal": 0,
            "instable_hausse": 0,
        },
        "tokens_chunks_stables": {
            "total": 380,
            "utile": 170,
            "neutre": 120,
            "genant": 90,
        },
    }


def test_ablation_report_refuse_note_nulle_ou_absente(tmp_path: Path) -> None:
    """Lève ValueError en citant le couple si une note vaut null ou manque."""
    notes_path, answers_path, m3_notes_path, questions_path = _write_synthetic_dataset(tmp_path)

    rows = [json.loads(line) for line in notes_path.read_text(encoding="utf-8").splitlines()]
    rows[4]["note"] = None
    _write_jsonl(notes_path, rows)

    with pytest.raises(ValueError) as exc_null:
        compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)
    assert "q1" in str(exc_null.value)
    assert "sans-chunk-c-utile" in str(exc_null.value)

    rows_missing = [r for r in rows if not (r["qid"] == "q1" and r["variante"] == "sans-chunk-c-neutre")]
    rows_missing[4]["note"] = "faux"
    _write_jsonl(notes_path, rows_missing)

    with pytest.raises(ValueError) as exc_missing:
        compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)
    assert "q1" in str(exc_missing.value)
    assert "sans-chunk-c-neutre" in str(exc_missing.value)


def test_ablation_report_refuse_retires_incoherent(tmp_path: Path) -> None:
    """Lève ValueError si retires a 2 éléments ou un id différent du nom de variante."""
    notes_path, answers_path, m3_notes_path, questions_path = _write_synthetic_dataset(tmp_path)
    base_answers = [json.loads(line) for line in answers_path.read_text(encoding="utf-8").splitlines()]

    two_items = [dict(row) for row in base_answers]
    two_items[4]["retires"] = ["chunk-c-utile", "chunk-c-autre"]
    _write_jsonl(answers_path, two_items)

    with pytest.raises(ValueError) as exc_two:
        compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)
    assert "q1" in str(exc_two.value)
    assert "sans-chunk-c-utile" in str(exc_two.value)

    mismatch = [dict(row) for row in base_answers]
    mismatch[4]["retires"] = ["chunk-autre"]
    _write_jsonl(answers_path, mismatch)

    with pytest.raises(ValueError) as exc_mismatch:
        compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)
    assert "q1" in str(exc_mismatch.value)
    assert "sans-chunk-c-utile" in str(exc_mismatch.value)


def test_ablation_report_chiffres_reels() -> None:
    """Vérifie tous les agrégats mesurés sur les 4 fichiers réels entiers."""
    report = compute_chunk_importance(
        DEFAULT_NOTES_PATH,
        DEFAULT_ANSWERS_PATH,
        DEFAULT_M3_NOTES_PATH,
        DEFAULT_QUESTIONS_PATH,
    )

    assert len(report["questions"]) == 30
    stables = [qid for qid, info in report["questions"].items() if info["stable"]]
    assert len(stables) == 25
    assert report["bruit"]["questions_instables"] == ["m01", "m13", "m18", "m22", "m23"]
    assert report["bruit"]["rep_vs_m3"] == {"baisse": 5, "egal": 53, "hausse": 2}
    assert report["bruit"]["hausses_chunk_stables"] == 5
    assert report["bruit"]["baisses_distracteurs_stables"] == 1
    assert report["bruit"]["retraits_chunk_stables"] == 187
    assert report["bruit"]["taux_changement_aleatoire_estime"] == 0.0321

    assert report["resume"]["chunk_stables"] == {"utile": 38, "neutre": 144, "genant": 5}
    assert report["resume"]["chunk_toutes"] == {"baisse": 62, "egal": 157, "hausse": 6}
    assert report["resume"]["groupe_stables"] == {
        "sans-chunks": {"baisse": 16, "egal": 9, "hausse": 0},
        "sans-historique": {"baisse": 1, "egal": 24, "hausse": 0},
    }
    assert report["resume"]["distracteurs"] == {
        "stable_baisse": 1,
        "stable_egal": 12,
        "stable_hausse": 0,
        "instable_baisse": 0,
        "instable_egal": 2,
        "instable_hausse": 0,
    }
    assert len(report["chunks"]) == 47
    assert list(report["chunks"]) == sorted(report["chunks"])


def test_ablation_report_tokens_coherents() -> None:
    """Vérifie [62, 411] sur les 225 variantes et un écart max <= 1 par chunk_id."""
    report = compute_chunk_importance(
        DEFAULT_NOTES_PATH,
        DEFAULT_ANSWERS_PATH,
        DEFAULT_M3_NOTES_PATH,
        DEFAULT_QUESTIONS_PATH,
    )

    tokens_by_chunk: dict[str, list[int]] = {}
    total_variantes = 0
    for q_info in report["questions"].values():
        for item in q_info["chunks"]:
            total_variantes += 1
            tok = item["tokens"]
            assert 62 <= tok <= 411
            tokens_by_chunk.setdefault(item["chunk_id"], []).append(tok)

    assert total_variantes == 225
    for cid, values in tokens_by_chunk.items():
        assert max(values) - min(values) <= 1, f"Écart de tokens > 1 pour {cid}: {values}"


def test_ablation_report_fichier_genere_a_jour() -> None:
    """data/eval/m4-chunk-importance.json existe et égale compute_chunk_importance(...)."""
    assert DEFAULT_OUT_PATH.exists()
    on_disk = json.loads(DEFAULT_OUT_PATH.read_text(encoding="utf-8"))
    expected = compute_chunk_importance(
        DEFAULT_NOTES_PATH,
        DEFAULT_ANSWERS_PATH,
        DEFAULT_M3_NOTES_PATH,
        DEFAULT_QUESTIONS_PATH,
    )
    assert on_disk == expected


def test_ablation_report_cli_refuse_ecrasement(tmp_path: Path) -> None:
    """La CLI renvoie 1 sans --force sur un fichier existant et 0 avec --force."""
    notes_path, answers_path, m3_notes_path, questions_path = _write_synthetic_dataset(tmp_path)
    out_path = tmp_path / "report.json"
    out_path.write_text('{"sentinel": true}\n', encoding="utf-8")

    code_refuse = main(
        [
            "--notes",
            str(notes_path),
            "--answers",
            str(answers_path),
            "--m3-notes",
            str(m3_notes_path),
            "--questions",
            str(questions_path),
            "--out",
            str(out_path),
        ]
    )
    assert code_refuse == 1
    assert json.loads(out_path.read_text(encoding="utf-8")) == {"sentinel": True}

    code_force = main(
        [
            "--notes",
            str(notes_path),
            "--answers",
            str(answers_path),
            "--m3-notes",
            str(m3_notes_path),
            "--questions",
            str(questions_path),
            "--out",
            str(out_path),
            "--force",
        ]
    )
    assert code_force == 0
    written = json.loads(out_path.read_text(encoding="utf-8"))
    assert written == compute_chunk_importance(
        notes_path, answers_path, m3_notes_path, questions_path
    )
