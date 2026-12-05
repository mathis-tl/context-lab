"""Tests unitaires de la fiche de notation humaine à l'aveugle (M3b)."""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest

from lab.calibration import VALID_NOTES, build_sheet, main, parse_sheet, write_sheet

QUESTIONS_PATH = Path("data/questions.json")
ANSWERS_PATH = Path("data/eval/m2-answers.jsonl")
QUESTIONS_M3_PATH = Path("data/questions-m3.json")
ANSWERS_M3_PATH = Path("data/eval/m3-answers.jsonl")
JUDGE_M3_NOTES_PATH = Path("data/eval/judge-m3-notes.jsonl")
CALIBRATION_M3_PATH = Path("data/eval/calibration-m3.md")
EXPECTED_JUDGE_M3_SHA256 = "c3b30593f182cc51e6ce4f4519be5a96daf5a74990833080e4846006baac7b22"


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


def test_judge_m3_notes_snapshot() -> None:
    """Le snapshot judge-m3-notes.jsonl a 30 lignes, les 30 qid M3, notes 18/7/5 et le sha256 attendu."""
    raw_bytes = JUDGE_M3_NOTES_PATH.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == EXPECTED_JUDGE_M3_SHA256

    lines = [line for line in raw_bytes.decode("utf-8").splitlines() if line.strip()]
    assert len(lines) == 30
    notes_rows = [json.loads(line) for line in lines]

    questions_m3 = json.loads(QUESTIONS_M3_PATH.read_text(encoding="utf-8"))
    assert [row["qid"] for row in notes_rows] == [q["id"] for q in questions_m3]

    counts = {"juste": 0, "partiel": 0, "faux": 0}
    for row in notes_rows:
        note = row["note"]
        assert note in VALID_NOTES
        counts[note] += 1
    assert counts == {"juste": 18, "partiel": 7, "faux": 5}


def test_selection_m3_regle_cas_douteux() -> None:
    """Recalcule la sélection des 10 cas douteux depuis m3-answers.jsonl et judge-m3-notes.jsonl."""
    answers = {
        row["qid"]: row
        for row in (
            json.loads(line)
            for line in ANSWERS_M3_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }
    judge_notes = {
        row["qid"]: row["note"]
        for row in (
            json.loads(line)
            for line in JUDGE_M3_NOTES_PATH.read_text(encoding="utf-8").splitlines()
            if line.strip()
        )
    }

    selected = sorted(
        qid
        for qid, note in judge_notes.items()
        if (note == "juste" and not answers[qid]["contexte_couvre_ancres"])
        or (note == "faux" and answers[qid]["contexte_couvre_ancres"])
        or (note == "partiel" and answers[qid]["contexte_couvre_ancres"])
    )
    assert selected == [
        "m03",
        "m06",
        "m07",
        "m12",
        "m15",
        "m16",
        "m23",
        "m25",
        "m27",
        "m29",
    ]


def test_sheet_m3_dix_sections_aveugle() -> None:
    """data/eval/calibration-m3.md contient l'en-tête (M3), les 10 sections sans aucune fuite du juge."""
    assert CALIBRATION_M3_PATH.exists()
    text = CALIBRATION_M3_PATH.read_text(encoding="utf-8")
    assert text.splitlines()[0] == "# Fiche de notation humaine à l'aveugle (M3)"

    expected_qids = ["m03", "m06", "m07", "m12", "m15", "m16", "m23", "m25", "m27", "m29"]
    headers = re.findall(r"^## (m\d+)$", text, flags=re.MULTILINE)
    assert headers == expected_qids

    parsed = parse_sheet(text)
    assert list(parsed.keys()) == expected_qids

    lowered = text.lower()
    assert "contexte_couvre_ancres" not in lowered
    assert "justification" not in lowered

    for line in JUDGE_M3_NOTES_PATH.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        justif = json.loads(line).get("justification", "").strip()
        if justif:
            assert justif.lower() not in lowered


def test_write_sheet_qids_inconnus_leve(tmp_path: Path) -> None:
    """write_sheet avec un qid inconnu lève ValueError en citant ce qid et n'écrit rien."""
    target = tmp_path / "calibration-m3.md"
    with pytest.raises(ValueError) as exc_info:
        write_sheet(
            out_path=target,
            questions_path=QUESTIONS_M3_PATH,
            answers_path=ANSWERS_M3_PATH,
            qids=["m99"],
            titre="M3",
        )
    assert "m99" in str(exc_info.value)
    assert not target.exists()


def test_sheet_titre_defaut_inchange() -> None:
    """build_sheet sans titre donne la même chaîne qu'avec titre='M2' et l'en-tête (M2)."""
    questions, answers = _load_real_data()
    default_sheet = build_sheet(questions, answers)
    explicit_sheet = build_sheet(questions, answers, titre="M2")
    assert default_sheet == explicit_sheet
    assert default_sheet.splitlines()[0] == "# Fiche de notation humaine à l'aveugle (M2)"
