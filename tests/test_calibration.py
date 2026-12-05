"""Tests unitaires de la fiche de notation humaine à l'aveugle (M3b)."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from lab.calibration import build_sheet, main, parse_sheet

QUESTIONS_PATH = Path("data/questions.json")
ANSWERS_PATH = Path("data/eval/m2-answers.jsonl")


def _load_real_data() -> tuple[list[dict], list[dict]]:
    questions = json.loads(QUESTIONS_PATH.read_text(encoding="utf-8"))
    answers = [
        json.loads(line)
        for line in ANSWERS_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    return questions, answers


def test_sheet_40_sections_sans_indice() -> None:
    """La fiche contient les 40 questions et réponses sans aucun indice ni champ interdit."""
    questions, answers = _load_real_data()
    sheet = build_sheet(questions, answers)

    headers = re.findall(r"^## (q\d+)$", sheet, flags=re.MULTILINE)
    assert len(headers) == 40
    assert headers == [q["id"] for q in questions]

    for q, ans in zip(questions, answers, strict=True):
        assert q["answer"] in sheet
        assert ans["reponse"] in sheet

    lowered = sheet.lower()
    for forbidden in ("sources", "n_appels", "usage", "trace_ids", "contexte_couvre_ancres", "juge"):
        assert forbidden not in lowered


def test_sheet_refuse_qid_differents() -> None:
    """build_sheet lève ValueError si les qid des questions et réponses diffèrent."""
    questions, answers = _load_real_data()
    with pytest.raises(ValueError):
        build_sheet(questions, answers[:-1])


def test_parse_sheet_aller_retour() -> None:
    """Une fiche vierge retourne 40 None ; 3 notes remplies (dont 'Partiel') sont lues."""
    questions, answers = _load_real_data()
    sheet = build_sheet(questions, answers)

    parsed_blank = parse_sheet(sheet)
    assert len(parsed_blank) == 40
    assert all(val is None for val in parsed_blank.values())

    edited = sheet
    edited = edited.replace("## q01\n", "## q01\n", 1)
    # Remplit exactement 3 notes dans les sections q01, q10 et q24.
    sections = edited.split("\n## ")
    updated_sections = []
    replacements = {"q01": "juste", "q10": "  Partiel ", "q24": "faux"}
    for idx, part in enumerate(sections):
        if idx > 0:
            qid = part.splitlines()[0].strip()
            if qid in replacements:
                part = re.sub(
                    r"^Note\s*:.*$",
                    f"Note : {replacements[qid]}",
                    part,
                    count=1,
                    flags=re.MULTILINE,
                )
        updated_sections.append(part)
    edited = "\n## ".join(updated_sections)

    parsed = parse_sheet(edited)
    assert len(parsed) == 40
    assert parsed["q01"] == "juste"
    assert parsed["q10"] == "partiel"
    assert parsed["q24"] == "faux"
    none_count = sum(1 for v in parsed.values() if v is None)
    assert none_count == 37


def test_parse_sheet_note_hors_bareme() -> None:
    """Une note hors barème ('bof') sur q05 lève ValueError en citant q05."""
    questions, answers = _load_real_data()
    sheet = build_sheet(questions, answers)

    sections = sheet.split("\n## ")
    updated = []
    for idx, part in enumerate(sections):
        if idx > 0 and part.splitlines()[0].strip() == "q05":
            part = re.sub(
                r"^Note\s*:.*$",
                "Note : bof",
                part,
                count=1,
                flags=re.MULTILINE,
            )
        updated.append(part)
    bad_sheet = "\n## ".join(updated)

    with pytest.raises(ValueError) as exc_info:
        parse_sheet(bad_sheet)

    assert "q05" in str(exc_info.value)


def test_write_refuse_ecraser(tmp_path: Path) -> None:
    """Le CLI --write refuse d'écraser un fichier existant (code 1, contenu inchangé)."""
    target = tmp_path / "calibration.md"
    original = "contenu existant à préserver\n"
    target.write_text(original, encoding="utf-8")

    code = main(["--write", str(target)])
    assert code == 1
    assert target.read_text(encoding="utf-8") == original
