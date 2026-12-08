"""Tests unitaires et d'intégration du rapport comparatif des politiques M5 (sans réseau)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from lab.policy_report import compute_policy_report, main


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """Écrit une liste de dictionnaires au format JSONL."""
    content = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    path.write_text(content + ("\n" if rows else ""), encoding="utf-8")


def _write_synthetic_policy_dataset(
    tmp_path: Path,
) -> tuple[Path, Path, Path, Path, Path, Path, Path]:
    """Construit un jeu synthétique à 3 questions (q1, q2 stables ; q3 instable)."""
    questions = [
        {"id": "q1", "question": "Q1 ?"},
        {"id": "q2", "question": "Q2 ?"},
        {"id": "q3", "question": "Q3 ?"},
    ]
    m3_notes = [
        {"qid": "q1", "note": "juste"},
        {"qid": "q2", "note": "partiel"},
        {"qid": "q3", "note": "faux"},
    ]
    m4_notes = [
        {"qid": "q1", "variante": "rep-1", "niveau": "bruit", "note": "juste"},
        {"qid": "q1", "variante": "rep-2", "niveau": "bruit", "note": "juste"},
        {"qid": "q2", "variante": "rep-1", "niveau": "bruit", "note": "partiel"},
        {"qid": "q2", "variante": "rep-2", "niveau": "bruit", "note": "partiel"},
        {"qid": "q3", "variante": "rep-1", "niveau": "bruit", "note": "partiel"},
        {"qid": "q3", "variante": "rep-2", "niveau": "bruit", "note": "faux"},
    ]
    importance = {
        "questions": {
            "q1": {
                "reference": "juste",
                "stable": True,
                "rep_1": "juste",
                "rep_2": "juste",
                "chunks": [
                    {"chunk_id": "c1", "delta": -1, "statut": "utile", "tokens": 100, "distracteur": False},
                    {"chunk_id": "c2", "delta": 0, "statut": "neutre", "tokens": 200, "distracteur": False},
                ],
            },
            "q2": {
                "reference": "partiel",
                "stable": True,
                "rep_1": "partiel",
                "rep_2": "partiel",
                "chunks": [
                    {"chunk_id": "c3", "delta": -1, "statut": "utile", "tokens": 150, "distracteur": False},
                    {"chunk_id": "c4", "delta": 0, "statut": "neutre", "tokens": 250, "distracteur": True},
                ],
            },
            "q3": {
                "reference": "faux",
                "stable": False,
                "rep_1": "partiel",
                "rep_2": "faux",
                "chunks": [
                    {"chunk_id": "c5", "delta": 0, "statut": "non_concluant", "tokens": 300, "distracteur": False},
                ],
            },
        }
    }

    # Chunks totaux : q1=300, q2=400, q3=300 => complet=1000
    # top-3 : retire rien => tokens_chunks=1000, tokens_est=(1100, 1200, 1000) -> moy=1100.0
    # top-5 : retire c2 (200) sur q1 => tokens_chunks=800, tokens_est=(900, 1200, 1000) -> moy=1033.33
    # oracle : garde delta<0 => q1:{c1}(100), q2:{c3}(150), q3:{}(0) => tokens_chunks=250, tokens_est=(400, 500, 300) -> moy=400.0
    retires_map = {
        "top-3": {"q1": [], "q2": [], "q3": []},
        "top-5": {"q1": ["chunk-c2"], "q2": [], "q3": []},
        "oracle": {"q1": ["chunk-c2"], "q2": ["chunk-c4"], "q3": ["chunk-c5"]},
    }
    tokens_est_map = {
        "top-3": {"q1": 1100, "q2": 1200, "q3": 1000},
        "top-5": {"q1": 900, "q2": 1200, "q3": 1000},
        "oracle": {"q1": 400, "q2": 500, "q3": 300},
    }
    # Notes M5 :
    # top-3: q1 (juste, juste) vs M3 juste => egal, egal; accord=True
    #        q2 (juste, partiel) vs M3 partiel => hausse, egal; accord=False
    #        q3 (partiel, partiel) vs M3 faux => hausse, hausse; accord=True
    # top-5: q1 (partiel, faux) vs M3 juste => baisse, baisse; accord=False
    #        q2 (partiel, partiel) vs M3 partiel => egal, egal; accord=True
    #        q3 (faux, faux) vs M3 faux => egal, egal; accord=True
    # oracle: q1 (juste, juste) vs M3 juste => egal, egal; accord=True
    #         q2 (juste, juste) vs M3 partiel => hausse, hausse; accord=True
    #         q3 (faux, juste) vs M3 faux => egal, hausse; accord=False
    notes_map = {
        "top-3": {"q1": ("juste", "juste"), "q2": ("juste", "partiel"), "q3": ("partiel", "partiel")},
        "top-5": {"q1": ("partiel", "faux"), "q2": ("partiel", "partiel"), "q3": ("faux", "faux")},
        "oracle": {"q1": ("juste", "juste"), "q2": ("juste", "juste"), "q3": ("faux", "juste")},
    }

    answers_rows: list[dict[str, Any]] = []
    notes_rows: list[dict[str, Any]] = []
    for pol in ("top-3", "top-5", "oracle"):
        for qid in ("q1", "q2", "q3"):
            for rep in (1, 2):
                var = f"{pol}-rep-{rep}"
                answers_rows.append(
                    {
                        "qid": qid,
                        "variante": var,
                        "niveau": "politique",
                        "repetition": rep,
                        "retires": retires_map[pol][qid],
                        "tokens_est": tokens_est_map[pol][qid],
                    }
                )
                notes_rows.append(
                    {
                        "qid": qid,
                        "variante": var,
                        "niveau": "politique",
                        "note": notes_map[pol][qid][rep - 1],
                    }
                )

    m4_answers = [
        {"qid": "q1", "variante": "rep-1", "niveau": "bruit", "tokens_est": 1200},
        {"qid": "q2", "variante": "rep-1", "niveau": "bruit", "tokens_est": 1300},
        {"qid": "q3", "variante": "rep-1", "niveau": "bruit", "tokens_est": 1100},
    ]
    m4_answers_path = tmp_path / "m4-answers.jsonl"
    questions_path = tmp_path / "questions.json"
    m3_notes_path = tmp_path / "m3-notes.jsonl"
    m4_notes_path = tmp_path / "m4-notes.jsonl"
    importance_path = tmp_path / "importance.json"
    answers_path = tmp_path / "m5-answers.jsonl"
    notes_path = tmp_path / "m5-notes.jsonl"

    questions_path.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    importance_path.write_text(json.dumps(importance, ensure_ascii=False), encoding="utf-8")
    _write_jsonl(m3_notes_path, m3_notes)
    _write_jsonl(m4_notes_path, m4_notes)
    _write_jsonl(m4_answers_path, m4_answers)
    _write_jsonl(answers_path, answers_rows)
    _write_jsonl(notes_path, notes_rows)
    return (
        notes_path,
        answers_path,
        m3_notes_path,
        importance_path,
        questions_path,
        m4_notes_path,
        m4_answers_path,
    )


def test_policy_report_counts(tmp_path: Path) -> None:
    """H2 : tokens_chunks, rang_moyen, vs_m3, accord_rep exacts, doublon ValueError et refus sans --force."""
    (
        notes_path,
        answers_path,
        m3_notes_path,
        importance_path,
        questions_path,
        m4_notes_path,
        m4_answers_path,
    ) = _write_synthetic_policy_dataset(tmp_path)

    report = compute_policy_report(
        notes_path=notes_path,
        answers_path=answers_path,
        m3_notes_path=m3_notes_path,
        importance_path=importance_path,
        questions_path=questions_path,
        m4_notes_path=m4_notes_path,
        m4_answers_path=m4_answers_path,
    )

    assert report["nb_questions"] == 3
    assert report["nb_stables"] == 2
    assert report["questions_instables"] == ["q3"]

    complet = report["complet"]
    assert complet["tokens_chunks"] == 1000
    assert complet["tokens_prompt_moyen"] == pytest.approx(1200.0, abs=1e-2)
    assert complet["accord_rep"] == 2
    # M4 rep ranks: q1=(2,2), q2=(1,1), q3=(1,0) => toutes: 7/6, stables: 6/4=1.5
    assert complet["rang_moyen"]["toutes"] == pytest.approx(7 / 6, abs=1e-4)
    assert complet["rang_moyen"]["stables"] == pytest.approx(1.5, abs=1e-4)

    top3 = report["politiques"]["top-3"]
    assert top3["tokens_chunks"] == 1000
    assert top3["tokens_prompt_moyen"] == pytest.approx(1100.0, abs=1e-2)
    # top-3 ranks: q1(2,2), q2(2,1), q3(1,1) => toutes: 9/6=1.5, stables: 7/4=1.75
    assert top3["rang_moyen"] == {"toutes": 1.5, "stables": 1.75}
    assert top3["vs_m3"] == {
        "rep_1": {
            "toutes": {"baisse": 0, "egal": 1, "hausse": 2},
            "stables": {"baisse": 0, "egal": 1, "hausse": 1},
        },
        "rep_2": {
            "toutes": {"baisse": 0, "egal": 2, "hausse": 1},
            "stables": {"baisse": 0, "egal": 2, "hausse": 0},
        },
    }
    assert top3["accord_rep"] == 2

    top5 = report["politiques"]["top-5"]
    assert top5["tokens_chunks"] == 800
    assert top5["tokens_prompt_moyen"] == pytest.approx(1033.33, abs=1e-2)
    # top-5 ranks: q1(1,0), q2(1,1), q3(0,0) => toutes: 3/6=0.5, stables: 3/4=0.75
    assert top5["rang_moyen"] == {"toutes": 0.5, "stables": 0.75}
    assert top5["vs_m3"] == {
        "rep_1": {
            "toutes": {"baisse": 1, "egal": 2, "hausse": 0},
            "stables": {"baisse": 1, "egal": 1, "hausse": 0},
        },
        "rep_2": {
            "toutes": {"baisse": 1, "egal": 2, "hausse": 0},
            "stables": {"baisse": 1, "egal": 1, "hausse": 0},
        },
    }
    assert top5["accord_rep"] == 2

    oracle = report["politiques"]["oracle"]
    assert oracle["tokens_chunks"] == 250
    assert oracle["tokens_prompt_moyen"] == pytest.approx(400.0, abs=1e-2)
    # oracle ranks: q1(2,2), q2(2,2), q3(0,2) => toutes: 10/6, stables: 8/4=2.0
    assert oracle["rang_moyen"] == {"toutes": round(10 / 6, 4), "stables": 2.0}
    assert oracle["vs_m3"] == {
        "rep_1": {
            "toutes": {"baisse": 0, "egal": 2, "hausse": 1},
            "stables": {"baisse": 0, "egal": 1, "hausse": 1},
        },
        "rep_2": {
            "toutes": {"baisse": 0, "egal": 1, "hausse": 2},
            "stables": {"baisse": 0, "egal": 1, "hausse": 1},
        },
    }
    assert oracle["accord_rep"] == 2

    # Doublon (qid, variante) -> ValueError
    dup_notes = tmp_path / "dup-notes.jsonl"
    raw_notes = [json.loads(l) for l in notes_path.read_text(encoding="utf-8").splitlines()]
    raw_notes.append(dict(raw_notes[0]))
    _write_jsonl(dup_notes, raw_notes)
    with pytest.raises(ValueError, match="top-3-rep-1"):
        compute_policy_report(
            notes_path=dup_notes,
            answers_path=answers_path,
            m3_notes_path=m3_notes_path,
            importance_path=importance_path,
            questions_path=questions_path,
            m4_notes_path=m4_notes_path,
            m4_answers_path=m4_answers_path,
        )

    # CLI : refus d'écraser sans --force (code 1), puis écriture avec --force (code 0)
    out_path = tmp_path / "m5-policies.json"
    out_path.write_text('{"sentinel": true}\n', encoding="utf-8")
    argv = [
        "--notes",
        str(notes_path),
        "--answers",
        str(answers_path),
        "--m3-notes",
        str(m3_notes_path),
        "--importance",
        str(importance_path),
        "--questions",
        str(questions_path),
        "--m4-notes",
        str(m4_notes_path),
        "--m4-answers",
        str(m4_answers_path),
        "--out",
        str(out_path),
    ]
    assert main(argv) == 1
    assert json.loads(out_path.read_text(encoding="utf-8")) == {"sentinel": True}
    assert main([*argv, "--force"]) == 0
    assert json.loads(out_path.read_text(encoding="utf-8")) == report


def test_policy_report_erreurs_validation(tmp_path: Path) -> None:
    """Lève ValueError sur note nulle, hors barème, qid inconnu ou politique incomplète."""
    (
        notes_path,
        answers_path,
        m3_notes_path,
        importance_path,
        questions_path,
        m4_notes_path,
        m4_answers_path,
    ) = _write_synthetic_policy_dataset(tmp_path)
    base_notes = [json.loads(l) for l in notes_path.read_text(encoding="utf-8").splitlines()]
    base_answers = [json.loads(l) for l in answers_path.read_text(encoding="utf-8").splitlines()]

    # Note nulle
    bad_null = [dict(r) for r in base_notes]
    bad_null[0]["note"] = None
    _write_jsonl(notes_path, bad_null)
    with pytest.raises(ValueError, match="top-3-rep-1"):
        compute_policy_report(
            notes_path,
            answers_path,
            m3_notes_path,
            importance_path,
            questions_path,
            m4_notes_path,
            m4_answers_path,
        )

    # Note hors barème
    bad_scale = [dict(r) for r in base_notes]
    bad_scale[0]["note"] = "excellent"
    _write_jsonl(notes_path, bad_scale)
    with pytest.raises(ValueError, match="hors barème"):
        compute_policy_report(
            notes_path,
            answers_path,
            m3_notes_path,
            importance_path,
            questions_path,
            m4_notes_path,
            m4_answers_path,
        )

    # qid inconnu
    bad_qid = [dict(r) for r in base_notes]
    bad_qid.append({"qid": "q99", "variante": "top-3-rep-1", "niveau": "politique", "note": "juste"})
    _write_jsonl(notes_path, bad_qid)
    with pytest.raises(ValueError, match="q99"):
        compute_policy_report(
            notes_path,
            answers_path,
            m3_notes_path,
            importance_path,
            questions_path,
            m4_notes_path,
            m4_answers_path,
        )

    # Politique incomplète (une ligne manquante)
    _write_jsonl(notes_path, base_notes[:-1])
    _write_jsonl(answers_path, base_answers[:-1])
    with pytest.raises(ValueError, match="incomplète"):
        compute_policy_report(
            notes_path,
            answers_path,
            m3_notes_path,
            importance_path,
            questions_path,
            m4_notes_path,
            m4_answers_path,
        )


def test_policy_report_requires_m4_files(tmp_path: Path) -> None:
    """Lève ValueError si le fichier de réponses M4 est absent ou si une note rep-2 manque."""
    (
        notes_path,
        answers_path,
        m3_notes_path,
        importance_path,
        questions_path,
        m4_notes_path,
        m4_answers_path,
    ) = _write_synthetic_policy_dataset(tmp_path)

    missing_answers = tmp_path / "absent-m4-answers.jsonl"
    with pytest.raises(ValueError, match=str(missing_answers.name)):
        compute_policy_report(
            notes_path=notes_path,
            answers_path=answers_path,
            m3_notes_path=m3_notes_path,
            importance_path=importance_path,
            questions_path=questions_path,
            m4_notes_path=m4_notes_path,
            m4_answers_path=missing_answers,
        )

    raw_m4_notes = [json.loads(l) for l in m4_notes_path.read_text(encoding="utf-8").splitlines()]
    without_q2_rep2 = [
        r for r in raw_m4_notes if not (r["qid"] == "q2" and r["variante"] == "rep-2")
    ]
    _write_jsonl(m4_notes_path, without_q2_rep2)
    with pytest.raises(ValueError, match="q2"):
        compute_policy_report(
            notes_path=notes_path,
            answers_path=answers_path,
            m3_notes_path=m3_notes_path,
            importance_path=importance_path,
            questions_path=questions_path,
            m4_notes_path=m4_notes_path,
            m4_answers_path=m4_answers_path,
        )


def test_policy_report_custom_policies(tmp_path: Path) -> None:
    """compute_policy_report accepte une séquence de politiques personnalisée (ex. pert-05, pert-08)."""
    (
        _,
        _,
        m3_notes_path,
        importance_path,
        questions_path,
        m4_notes_path,
        m4_answers_path,
    ) = _write_synthetic_policy_dataset(tmp_path)

    answers_rows: list[dict[str, Any]] = []
    notes_rows: list[dict[str, Any]] = []
    retires_map = {
        "pert-05": {"q1": ["chunk-c2"], "q2": [], "q3": []},
        "pert-08": {"q1": [], "q2": [], "q3": []},
    }
    for pol in ("pert-05", "pert-08"):
        for qid in ("q1", "q2", "q3"):
            for rep in (1, 2):
                var = f"{pol}-rep-{rep}"
                answers_rows.append(
                    {
                        "qid": qid,
                        "variante": var,
                        "niveau": "pertinence",
                        "repetition": rep,
                        "retires": retires_map[pol][qid],
                        "tokens_est": 900 if pol == "pert-05" else 1100,
                    }
                )
                notes_rows.append(
                    {
                        "qid": qid,
                        "variante": var,
                        "niveau": "pertinence",
                        "note": "juste",
                    }
                )

    answers_path = tmp_path / "pert-answers.jsonl"
    notes_path = tmp_path / "pert-notes.jsonl"
    _write_jsonl(answers_path, answers_rows)
    _write_jsonl(notes_path, notes_rows)

    report = compute_policy_report(
        notes_path=notes_path,
        answers_path=answers_path,
        m3_notes_path=m3_notes_path,
        importance_path=importance_path,
        questions_path=questions_path,
        m4_notes_path=m4_notes_path,
        m4_answers_path=m4_answers_path,
        politiques=("pert-05", "pert-08"),
    )
    assert list(report["politiques"].keys()) == ["pert-05", "pert-08"]
    assert report["politiques"]["pert-05"]["tokens_chunks"] == 800
    assert report["politiques"]["pert-08"]["tokens_chunks"] == 1000
