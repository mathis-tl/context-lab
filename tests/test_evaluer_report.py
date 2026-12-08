"""Tests unitaires du rapport sur les politiques de contexte evaluer (sans réseau)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from lab.evaluer_report import compute_evaluer_report, main


def _write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    """Écrit une liste de dictionnaires au format JSONL."""
    content = "\n".join(json.dumps(row, ensure_ascii=False) for row in rows)
    path.write_text(content + ("\n" if rows else ""), encoding="utf-8")


def _write_synthetic_evaluer_dataset(tmp_path: Path) -> tuple[Path, Path]:
    """Construit un jeu synthétique evaluer à 2 entrées rang 1-2 (plus 1 entrée rang 3 ignorée)."""
    contexts = {
        "variant": "fixed-1600",
        "run": "synth",
        "node": "evaluer",
        "questions": {
            "e1-2": {"qid": "e1", "rang_evaluer": 1, "segments": [], "prompt_sha256": "a", "decision_m3": False},
            "e2-3": {"qid": "e2", "rang_evaluer": 2, "segments": [], "prompt_sha256": "b", "decision_m3": True},
            "e2-4": {"qid": "e2", "rang_evaluer": 3, "segments": [], "prompt_sha256": "c", "decision_m3": False},
        },
    }
    decisions = {
        "ev-complet": {"e1-2": (False, False), "e2-3": (True, False)},
        "ev-top3": {"e1-2": (True, False), "e2-3": (False, False)},
        "ev-pert08": {"e1-2": (False, None), "e2-3": (True, False)},
        "ev-tronc400": {"e1-2": (False, False), "e2-3": (True, True)},
    }
    tokens = {
        "ev-complet": {"e1-2": 2000, "e2-3": 3000},
        "ev-top3": {"e1-2": 1000, "e2-3": 1500},
        "ev-pert08": {"e1-2": 1800, "e2-3": 2200},
        "ev-tronc400": {"e1-2": 800, "e2-3": 900},
    }
    rows: list[dict[str, Any]] = []
    for key in ("e1-2", "e2-3"):
        entry = contexts["questions"][key]
        for pol in ("ev-complet", "ev-top3", "ev-pert08", "ev-tronc400"):
            for rep in (1, 2):
                val = decisions[pol][key][rep - 1]
                rows.append(
                    {
                        "qid": key,
                        "qid_m3": entry["qid"],
                        "rang_evaluer": entry["rang_evaluer"],
                        "variante": f"{pol}-rep-{rep}",
                        "niveau": "evaluer",
                        "repetition": rep,
                        "retires": [],
                        "tokens_est": tokens[pol][key],
                        "reponse": "{}",
                        "sources": [],
                        "parse_error": val is None,
                        "assez": val,
                        "from_cache": False,
                    }
                )

    contexts_path = tmp_path / "evaluer-contexts.json"
    answers_path = tmp_path / "evaluer-answers.jsonl"
    contexts_path.write_text(json.dumps(contexts, ensure_ascii=False), encoding="utf-8")
    _write_jsonl(answers_path, rows)
    return answers_path, contexts_path


def test_evaluer_report_counts(tmp_path: Path) -> None:
    """Vérifie vs_complet (2 sens), vs_m3, accord_rep, par_rang et ValueError sur ligne manquante/doublon/inconnue."""
    answers_path, contexts_path = _write_synthetic_evaluer_dataset(tmp_path)
    report = compute_evaluer_report(answers_path=answers_path, contexts_path=contexts_path)

    assert report["nb_contextes"] == 2
    assert report["par_rang"] == {"1": 1, "2": 1}

    complet = report["variantes"]["ev-complet"]
    assert complet["tokens_prompt_moyen"] == pytest.approx(2500.0, abs=1e-2)
    assert complet["parse_errors"] == 0
    assert complet["accord_rep"] == 1
    assert complet["vs_m3"] == {"rep_1": 2, "rep_2": 1}
    assert complet["vs_complet"] == {
        "rep_1": {"egal": 2, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 0},
        "rep_2": {"egal": 2, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 0},
    }

    top3 = report["variantes"]["ev-top3"]
    assert top3["tokens_prompt_moyen"] == pytest.approx(1250.0, abs=1e-2)
    assert top3["parse_errors"] == 0
    assert top3["accord_rep"] == 1
    assert top3["vs_m3"] == {"rep_1": 0, "rep_2": 1}
    assert top3["vs_complet"] == {
        "rep_1": {"egal": 0, "assez_au_lieu_de_chercher": 1, "chercher_au_lieu_de_assez": 1},
        "rep_2": {"egal": 2, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 0},
    }
    assert top3["par_rang"]["1"] == {
        "nb_contextes": 1,
        "tokens_prompt_moyen": 1000.0,
        "parse_errors": 0,
        "accord_rep": 0,
        "vs_m3": {"rep_1": 0, "rep_2": 1},
        "vs_complet": {
            "rep_1": {"egal": 0, "assez_au_lieu_de_chercher": 1, "chercher_au_lieu_de_assez": 0},
            "rep_2": {"egal": 1, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 0},
        },
    }
    assert top3["par_rang"]["2"] == {
        "nb_contextes": 1,
        "tokens_prompt_moyen": 1500.0,
        "parse_errors": 0,
        "accord_rep": 1,
        "vs_m3": {"rep_1": 0, "rep_2": 0},
        "vs_complet": {
            "rep_1": {"egal": 0, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 1},
            "rep_2": {"egal": 1, "assez_au_lieu_de_chercher": 0, "chercher_au_lieu_de_assez": 0},
        },
    }

    pert08 = report["variantes"]["ev-pert08"]
    assert pert08["parse_errors"] == 1
    assert pert08["accord_rep"] == 0
    assert pert08["vs_m3"] == {"rep_1": 2, "rep_2": 0}

    tronc = report["variantes"]["ev-tronc400"]
    assert tronc["parse_errors"] == 0
    assert tronc["accord_rep"] == 2
    assert tronc["vs_m3"] == {"rep_1": 2, "rep_2": 2}

    # Ligne manquante -> ValueError
    raw_rows = [json.loads(line) for line in answers_path.read_text(encoding="utf-8").splitlines()]
    missing_path = tmp_path / "missing.jsonl"
    _write_jsonl(missing_path, raw_rows[:-1])
    with pytest.raises(ValueError):
        compute_evaluer_report(answers_path=missing_path, contexts_path=contexts_path)

    # Doublon -> ValueError
    dup_path = tmp_path / "dup.jsonl"
    _write_jsonl(dup_path, [*raw_rows, dict(raw_rows[0])])
    with pytest.raises(ValueError):
        compute_evaluer_report(answers_path=dup_path, contexts_path=contexts_path)

    # Clé inconnue -> ValueError
    unknown_row = dict(raw_rows[0], qid="e99-2")
    unknown_path = tmp_path / "unknown.jsonl"
    _write_jsonl(unknown_path, [*raw_rows, unknown_row])
    with pytest.raises(ValueError):
        compute_evaluer_report(answers_path=unknown_path, contexts_path=contexts_path)

    # CLI : écriture, refus sans --force, écrasement avec --force
    out_path = tmp_path / "out.json"
    assert main(["--answers", str(answers_path), "--contexts", str(contexts_path), "--out", str(out_path)]) == 0
    assert out_path.exists()
    assert main(["--answers", str(answers_path), "--contexts", str(contexts_path), "--out", str(out_path)]) == 1
    assert main(["--answers", str(answers_path), "--contexts", str(contexts_path), "--out", str(out_path), "--force"]) == 0
