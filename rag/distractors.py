"""Sélection déterministe de distracteurs plantés pour les questions multi-étapes M3.

Pour chaque question paire du jeu M3, ce module choisit un vrai chunk fixed-1600 du corpus
qui partage du vocabulaire (score TF-IDF maximal) tout en étant inutile (aucune ancre de la
question, et aucune zone commune avec les ancres).
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from rag.chunking import make_chunks
from rag.corpus import load_pages
from rag.lexical import tfidf_scores
from rag.questions import load_questions, zone_of_page
from rag.textnorm import normalize_for_match

DEFAULT_PAGES_PATH = Path("data/corpus/pages.jsonl")
DEFAULT_QUESTIONS_PATH = Path("data/questions-m3.json")
DEFAULT_REVIEW_PATH = Path("data/eval/distracteurs-m3.md")
DISTRACTOR_VARIANT = "fixed-1600"


def chunk_zones(chunk: dict) -> set[str]:
    """Renvoie l'ensemble des zones du corpus couvertes par un chunk de page_start à page_end.

    Entrée : chunk (dict) contenant les clés entières « page_start » et « page_end » (incluses).
    Comment : parcourt tous les numéros de page de page_start à page_end et applique zone_of_page.
    Exemple : un chunk sur les pages 122 à 123 renvoie {"11", "12"}.
    Sortie : set[str] des zones traversées par le chunk.
    Piège : lève ValueError si une page entre page_start et page_end est hors du corpus.
    """
    return {zone_of_page(p) for p in range(chunk["page_start"], chunk["page_end"] + 1)}


def pick_distractor(question: dict, chunks: list[dict]) -> dict:
    """Choisit le meilleur chunk distracteur par score TF-IDF en excluant ancres, zones et exclus.

    Entrée : question (dict) avec « id », « question », « needs » ([{page, anchor}]) et
    éventuellement « distractor_exclude » (list[str] de chunk_id à écarter) ;
    chunks (list[dict]) avec « id », « text », « page_start » et « page_end ».
    Comment : 1) calcule les scores TF-IDF question × chunks via tfidf_scores ; 2) détermine
    les zones des ancres, leurs formes normalisées et l'ensemble des chunk_id exclus ; 3) écarte
    tout chunk exclu, contenant une ancre normalisée ou dont chunk_zones croise les zones des
    ancres ; 4) retient le meilleur score, départagé en cas d'égalité par le plus petit chunk_id,
    et arrondit le score à 4 décimales.
    Exemple : si le chunk #1 est dans distractor_exclude et le #2 est dans la même Loi, le #3 est retenu.
    Sortie : dict {"chunk_id": str, "score": float}.
    Piège : lève ValueError en citant l'identifiant de la question si aucun chunk n'est candidat.
    """
    qid = question["id"]
    if not chunks:
        raise ValueError(f"{qid} : aucun chunk candidat pour le distracteur")

    scores = tfidf_scores([question["question"]], [c["text"] for c in chunks])[0]
    anchor_norms = [normalize_for_match(need["anchor"]) for need in question["needs"]]
    anchor_zones = {zone_of_page(need["page"]) for need in question["needs"]}
    excluded_ids = set(question.get("distractor_exclude") or ())

    candidats: list[tuple[float, str]] = []
    for chunk, score in zip(chunks, scores, strict=True):
        if chunk["id"] in excluded_ids:
            continue
        if not chunk_zones(chunk).isdisjoint(anchor_zones):
            continue
        chunk_norm = normalize_for_match(chunk["text"])
        if any(ancre and ancre in chunk_norm for ancre in anchor_norms):
            continue
        candidats.append((score, chunk["id"]))

    if not candidats:
        raise ValueError(f"{qid} : aucun chunk candidat pour le distracteur")

    meilleur_score, meilleur_id = min(candidats, key=lambda item: (-item[0], item[1]))
    return {"chunk_id": meilleur_id, "score": round(meilleur_score, 4)}


def _is_even_question(qid: str) -> bool:
    """Indique si l'identifiant de question (ex. m02) porte un numéro pair."""
    return len(qid) >= 2 and qid[1:].isdigit() and int(qid[1:]) % 2 == 0


def build_review_markdown(questions: list[dict], chunks_by_id: dict[str, dict]) -> str:
    """Construit la fiche Markdown de relecture humaine des distracteurs des questions paires.

    Entrée : questions (list[dict]) avec champ « distractor » sur les ids pairs, « chained »
    (booléen) et « etapes » (si enchaînée) ; chunks_by_id (dict[str, dict]) index des chunks
    fixed-1600 par identifiant.
    Comment : pour chaque question paire, écrit la question, la mention « Enchaînée : oui/non »,
    les étapes éventuelles, la liste des ancres avec leur page, puis le chunk_id, les pages et
    le texte complet du distracteur, suivis de « Inutile :  ».
    Exemple : pour m02, une section ## m02 prête à être annotée par oui ou non.
    Sortie : str en Markdown UTF-8 terminée par un saut de ligne.
    Piège : KeyError si une question paire n'a pas de champ « distractor » ou si le chunk est absent.
    """
    sections = [
        "# Relecture des distracteurs M3",
        (
            "Consigne : vérifier que chaque distracteur ne permet pas de répondre à la question, "
            "puis remplir `Inutile : oui` ou `Inutile : non`."
        ),
    ]
    for q in questions:
        if not _is_even_question(q["id"]):
            continue
        dist = q["distractor"]
        chunk = chunks_by_id[dist["chunk_id"]]
        enchainee = "oui" if q.get("chained") else "non"
        lignes = [
            f"## {q['id']}",
            "",
            f"**Question :** {q['question']}",
            "",
            f"Enchaînée : {enchainee}",
        ]
        if q.get("etapes"):
            lignes += ["", "**Étapes :**"]
            for etape in q["etapes"]:
                lignes.append(f"- {etape}")
        lignes += ["", "**Ancres :**"]
        for need in q["needs"]:
            lignes.append(f"- p.{need['page']} : « {need['anchor']} »")
        lignes += [
            "",
            (
                f"**Distracteur :** `{dist['chunk_id']}` "
                f"(p.{chunk['page_start']}–{chunk['page_end']}, score TF-IDF {dist['score']:.4f})"
            ),
            "",
            "```text",
            chunk["text"],
            "```",
            "",
            "Inutile : ",
        ]
        sections.append("\n".join(lignes))
    return "\n\n".join(sections) + "\n"


def main() -> None:
    """Point d'entrée CLI : calcule les distracteurs des questions paires et génère la fiche.

    Entrée : arguments CLI : --questions (défaut data/questions-m3.json), --pages
    (défaut data/corpus/pages.jsonl), --out (défaut data/eval/distracteurs-m3.md), --write.
    Comment : charge les pages, génère les 59 chunks fixed-1600, appelle pick_distractor pour
    chaque question d'id pair (et retire le champ sur les impaires), puis avec --write met à jour
    le fichier JSON (indent=2, ensure_ascii=False) et écrit la fiche Markdown de relecture.
    Sortie : aucune valeur ; affiche le nombre de distracteurs calculés.
    Piège : sans --write, les calculs sont faits et affichés sans modifier aucun fichier.
    """
    parser = argparse.ArgumentParser(
        description="Calcule les distracteurs TF-IDF des questions M3 paires et écrit la fiche."
    )
    parser.add_argument("--questions", default=str(DEFAULT_QUESTIONS_PATH), help="fichier JSON des questions M3")
    parser.add_argument("--pages", default=str(DEFAULT_PAGES_PATH), help="fichier pages.jsonl du corpus")
    parser.add_argument("--out", default=str(DEFAULT_REVIEW_PATH), help="fiche Markdown de relecture")
    parser.add_argument("--write", action="store_true", help="écrit les distracteurs et la fiche de relecture")
    args = parser.parse_args()

    pages = load_pages(args.pages)
    chunks = make_chunks(pages, DISTRACTOR_VARIANT)
    chunks_by_id = {c["id"]: c for c in chunks}
    questions = load_questions(args.questions)

    n_paires = 0
    for q in questions:
        if _is_even_question(q["id"]):
            q["distractor"] = pick_distractor(q, chunks)
            n_paires += 1
        else:
            q.pop("distractor", None)

    if args.write:
        q_path = Path(args.questions)
        q_path.write_text(
            json.dumps(questions, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(build_review_markdown(questions, chunks_by_id), encoding="utf-8")
        print(f"{n_paires} distracteurs écrits dans {q_path} et fiche générée dans {out_path}")
    else:
        print(f"{n_paires} distracteurs calculés (mode lecture seule, utiliser --write pour enregistrer)")


if __name__ == "__main__":
    main()
