"""Tests du jeu M3d1a : 30 questions multi-étapes et distracteurs plantés."""

from __future__ import annotations

import copy
from pathlib import Path

import pytest

from rag.chunking import make_chunks
from rag.corpus import load_pages
from rag.distractors import chunk_zones, pick_distractor
from rag.lexical import tfidf_scores
from rag.questions import (
    PLAGE_MODIFICATIONS,
    PLAGES_LOIS,
    check_distribution_m3,
    check_questions,
    load_questions,
    zone_of_page,
)
from rag.textnorm import normalize_for_match

PAGES_PATH = Path("data/corpus/pages.jsonl")
QUESTIONS_M3_PATH = Path("data/questions-m3.json")
ZONES_VALIDES = {str(loi) for loi in PLAGES_LOIS} | {"modifications"}


def test_zone_couvre_toutes_les_pages() -> None:
    pages = load_pages(PAGES_PATH)
    assert len(pages) == 68
    for page in pages:
        zone = zone_of_page(page["page"])
        assert zone in ZONES_VALIDES
    assert zone_of_page(PLAGES_LOIS[11][0]) == "11"
    assert zone_of_page(PLAGES_LOIS[17][1]) == "17"
    assert zone_of_page(PLAGE_MODIFICATIONS[0]) == "modifications"
    assert zone_of_page(PLAGE_MODIFICATIONS[1]) == "modifications"
    with pytest.raises(ValueError):
        zone_of_page(170)


def test_zones_de_chunk_a_cheval() -> None:
    pages = load_pages(PAGES_PATH)
    chunks = make_chunks(pages, "fixed-1600")
    assert len(chunks) == 59
    a_cheval = [c for c in chunks if len(chunk_zones(c)) >= 2]
    assert len(a_cheval) == 6


def test_questions_m3_check_questions_vide() -> None:
    pages = load_pages(PAGES_PATH)
    questions = load_questions(QUESTIONS_M3_PATH)
    assert len(questions) == 30
    assert check_questions(questions, pages) == []


def test_questions_m3_distribution_vide() -> None:
    questions = load_questions(QUESTIONS_M3_PATH)
    assert check_distribution_m3(questions) == []


def test_pick_distractor_exclut_ancre_et_zone() -> None:
    question = {
        "id": "m02",
        "question": "Rôle gardien penalty hors-jeu avertissement reprise",
        "type": "multi",
        "needs": [
            {"page": 117, "anchor": "Un joueur en position de hors-jeu"},
            {"page": 143, "anchor": "Le gardien de but doit rester sur sa ligne"},
        ],
        "answer": "Réponse factice.",
    }
    chunks = [
        {
            "id": "c-ancre",
            "text": "Rôle gardien penalty hors-jeu avertissement reprise. Un joueur en position de hors-jeu.",
            "page_start": 151,
            "page_end": 151,
        },
        {
            "id": "c-meme-zone",
            "text": "Rôle gardien penalty avertissement reprise pendant le match.",
            "page_start": 144,
            "page_end": 145,
        },
        {
            "id": "c-tiers",
            "text": "Gardien penalty reprise dans une autre loi du football.",
            "page_start": 155,
            "page_end": 156,
        },
        {
            "id": "c-loin",
            "text": "Corner botté depuis la surface de coin.",
            "page_start": 159,
            "page_end": 160,
        },
        {
            "id": "c-bruit",
            "text": "Touche effectuée à la main sur la ligne de touche.",
            "page_start": 152,
            "page_end": 152,
        },
    ]
    raw_scores = tfidf_scores([question["question"]], [c["text"] for c in chunks])[0]
    assert raw_scores[0] > raw_scores[1] > raw_scores[2] > raw_scores[3]

    res = pick_distractor(question, chunks)
    assert res["chunk_id"] == "c-tiers"
    assert res["score"] == round(raw_scores[2], 4)
    assert res["score"] > 0.0


def test_pick_distractor_sans_candidat_leve() -> None:
    question = {
        "id": "m04",
        "question": "Question test sans candidat valide",
        "type": "multi",
        "needs": [
            {"page": 117, "anchor": "ancre zone onze"},
            {"page": 123, "anchor": "ancre zone douze"},
        ],
        "answer": "Réponse factice.",
    }
    chunks = [
        {
            "id": "c-01",
            "text": "Texte en zone onze.",
            "page_start": 118,
            "page_end": 119,
        },
        {
            "id": "c-02",
            "text": "Texte en zone douze.",
            "page_start": 124,
            "page_end": 125,
        },
    ]
    with pytest.raises(ValueError, match="m04"):
        pick_distractor(question, chunks)


def test_distracteurs_m3_recalcules() -> None:
    pages = load_pages(PAGES_PATH)
    chunks = make_chunks(pages, "fixed-1600")
    chunks_by_id = {c["id"]: c for c in chunks}
    questions = load_questions(QUESTIONS_M3_PATH)

    paires = [q for q in questions if int(q["id"][1:]) % 2 == 0]
    impaires = [q for q in questions if int(q["id"][1:]) % 2 == 1]
    assert len(paires) == 15
    assert len(impaires) == 15

    for q in impaires:
        assert "distractor" not in q

    for q in paires:
        assert "distractor" in q
        recalcule = pick_distractor(q, chunks)
        assert q["distractor"] == recalcule
        chunk = chunks_by_id[q["distractor"]["chunk_id"]]
        chunk_norm = normalize_for_match(chunk["text"])
        for need in q["needs"]:
            assert normalize_for_match(need["anchor"]) not in chunk_norm
        anchor_zones = {zone_of_page(need["page"]) for need in q["needs"]}
        assert chunk_zones(chunk).isdisjoint(anchor_zones)


def test_questions_m3_enchainees() -> None:
    questions = load_questions(QUESTIONS_M3_PATH)
    assert len(questions) == 30
    enchainees = [q for q in questions if q.get("chained") is True]
    juxtaposees = [q for q in questions if q.get("chained") is False]
    assert len(enchainees) + len(juxtaposees) == 30
    assert len(enchainees) >= 11

    ids_enchainees = {q["id"] for q in enchainees}
    assert ids_enchainees == {
        "m02",
        "m03",
        "m07",
        "m08",
        "m09",
        "m10",
        "m15",
        "m18",
        "m24",
        "m27",
        "m29",
    }

    for q in enchainees:
        assert "etapes" in q and isinstance(q["etapes"], list)
        assert len(q["etapes"]) == len(q["needs"])
        for etape, need in zip(q["etapes"], q["needs"], strict=True):
            assert isinstance(etape, str)
            assert etape.startswith(f"p.{need['page']} :")

    for q in juxtaposees:
        assert "etapes" not in q


def test_pick_distractor_respecte_exclusion() -> None:
    question = {
        "id": "m12",
        "question": "Décompte visuel cinq secondes gardien corner surface de coin",
        "type": "multi",
        "needs": [
            {"page": 128, "anchor": "L’arbitre doit par ailleurs effectuer un décompte visuel"},
            {"page": 159, "anchor": "l’endroit où se situait le gardien au moment où l’infraction"},
        ],
        "answer": "Réponse factice.",
        "distractor_exclude": ["c-meilleur"],
    }
    chunks = [
        {
            "id": "c-meilleur",
            "text": "Décompte visuel cinq secondes gardien surface de coin sur touche.",
            "page_start": 151,
            "page_end": 152,
        },
        {
            "id": "c-suivant",
            "text": "Décompte visuel gardien sur coup de pied de but.",
            "page_start": 155,
            "page_end": 156,
        },
        {
            "id": "c-loin",
            "text": "Penalty botté depuis le point de réparation.",
            "page_start": 143,
            "page_end": 144,
        },
    ]
    raw_scores = tfidf_scores([question["question"]], [c["text"] for c in chunks])[0]
    assert raw_scores[0] > raw_scores[1] > raw_scores[2]

    res = pick_distractor(question, chunks)
    assert res["chunk_id"] == "c-suivant"
    assert res["score"] == round(raw_scores[1], 4)


def test_distribution_m3_rejette_etapes_mal_formees() -> None:
    questions = copy.deepcopy(load_questions(QUESTIONS_M3_PATH))
    cible = next(q for q in questions if q["id"] == "m01")
    cible["chained"] = True
    cible["etapes"] = [
        "p.999 : mauvaise page volontaire pour le test.",
        f"p.{cible['needs'][1]['page']} : deuxième étape valide.",
    ]
    erreurs = check_distribution_m3(questions)
    assert any("m01" in err for err in erreurs)


def test_distracteur_m12_sans_decompte_visuel() -> None:
    pages = load_pages(PAGES_PATH)
    chunks = make_chunks(pages, "fixed-1600")
    chunks_by_id = {c["id"]: c for c in chunks}
    questions = load_questions(QUESTIONS_M3_PATH)
    m12 = next(q for q in questions if q["id"] == "m12")

    chunk = chunks_by_id[m12["distractor"]["chunk_id"]]
    texte_norm = normalize_for_match(chunk["text"])
    assert "décompte visuel" not in texte_norm
    assert "main levée" not in texte_norm
    assert pick_distractor(m12, chunks) == m12["distractor"]
