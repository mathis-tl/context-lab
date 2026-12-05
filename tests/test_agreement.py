"""Tests unitaires et d'intégration de la mesure d'accord juge / humain (M3c)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.agreement import (
    LABELS,
    align,
    cohen_kappa,
    compute_agreement_report,
    confusion,
    disagreements,
    load_judge_notes,
)
from lab.calibration import parse_sheet

SHEET_PATH = Path("data/eval/calibration-m2.md")
JUDGE_PATH = Path("data/eval/judge-m2-notes.jsonl")


def test_kappa_accord_parfait() -> None:
    """Une matrice diagonale non dégénérée donne un kappa de 1.0."""
    matrix = [[3, 0, 0], [0, 2, 0], [0, 0, 1]]
    assert cohen_kappa(matrix) == pytest.approx(1.0)
    assert cohen_kappa(matrix, weights="linear") == pytest.approx(1.0)


def test_kappa_matrice_m3c() -> None:
    """La matrice M3c donne kappa=0.809 et kappa linéaire=0.835 (tolérance 1e-3)."""
    matrix = [[32, 2, 0], [0, 4, 0], [0, 0, 1]]
    assert cohen_kappa(matrix) == pytest.approx(0.809, abs=1e-3)
    assert cohen_kappa(matrix, weights="linear") == pytest.approx(0.835, abs=1e-3)


def test_kappa_une_seule_classe_leve() -> None:
    """Une seule classe des deux côtés (accord attendu 1) lève ValueError."""
    matrix = [[5, 0, 0], [0, 0, 0], [0, 0, 0]]
    with pytest.raises(ValueError):
        cohen_kappa(matrix)


def test_align_exclut_absents_et_nuls() -> None:
    """align exclut et trie les qids absents d'un côté ou valant None."""
    human = {"q01": "juste", "q02": "partiel", "q03": "faux", "q04": None}
    judge = {"q01": "juste", "q02": None, "q04": "juste", "q05": "faux"}

    communes, exclues = align(human, judge)
    assert communes == ["q01"]
    assert exclues == ["q02", "q03", "q04", "q05"]


def test_load_judge_notes_hors_bareme_leve(tmp_path: Path) -> None:
    """Une note hors barème ('bof') lève ValueError en citant le qid."""
    jsonl_path = tmp_path / "bad-judge.jsonl"
    jsonl_path.write_text(
        json.dumps({"qid": "q07", "note": "bof"}) + "\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError) as exc_info:
        load_judge_notes(jsonl_path)

    assert "q07" in str(exc_info.value)


def test_mesure_reelle_m3c() -> None:
    """Mesure complète sur les 40 questions réelles de calibration-m2 et judge-m2-notes."""
    human = parse_sheet(SHEET_PATH.read_text(encoding="utf-8"))
    judge = load_judge_notes(JUDGE_PATH)

    assert len(human) == 40
    assert len(judge) == 40
    assert LABELS == ("juste", "partiel", "faux")

    communes, exclues = align(human, judge)
    assert len(communes) == 39
    assert exclues == ["q03"]

    matrix = confusion(human, judge, communes)
    assert matrix == [[32, 2, 0], [0, 4, 0], [0, 0, 1]]

    total = sum(sum(row) for row in matrix)
    accord_brut = sum(matrix[i][i] for i in range(3)) / total
    assert accord_brut == pytest.approx(0.949, abs=1e-3)
    assert cohen_kappa(matrix) == pytest.approx(0.809, abs=1e-3)
    assert cohen_kappa(matrix, weights="linear") == pytest.approx(0.835, abs=1e-3)

    desaccords = disagreements(human, judge, communes)
    assert desaccords == [
        {"qid": "q15", "humain": "juste", "juge": "partiel"},
        {"qid": "q35", "humain": "juste", "juge": "partiel"},
    ]


def test_accord_sous_ensemble_exclut_non_notees(tmp_path: Path) -> None:
    """Une fiche partielle de 3 questions face à 5 notes du juge donne n_communes=3 et 2 exclues."""
    sheet_path = tmp_path / "sheet.md"
    sheet_path.write_text(
        "# Fiche de notation humaine à l'aveugle (M3)\n\n"
        "## m03\nNote : juste\n\n"
        "## m12\nNote : partiel\n\n"
        "## m27\nNote : faux\n",
        encoding="utf-8",
    )
    judge_path = tmp_path / "judge.jsonl"
    judge_rows = [
        {"qid": "m01", "note": "juste"},
        {"qid": "m03", "note": "juste"},
        {"qid": "m06", "note": "juste"},
        {"qid": "m12", "note": "partiel"},
        {"qid": "m27", "note": "juste"},
    ]
    judge_path.write_text(
        "\n".join(json.dumps(r) for r in judge_rows) + "\n",
        encoding="utf-8",
    )

    report = compute_agreement_report(sheet_path, judge_path)
    assert report["n_communes"] == 3
    assert report["exclues"] == ["m01", "m06"]
