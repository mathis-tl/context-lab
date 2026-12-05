"""Génération et relecture de la fiche de notation humaine à l'aveugle (M3b).

Usage : python -m lab.calibration --write data/eval/calibration-m2.md
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

VALID_NOTES = frozenset({"juste", "partiel", "faux"})
DEFAULT_QUESTIONS_PATH = Path("data/questions.json")
DEFAULT_ANSWERS_PATH = Path("data/eval/m2-answers.jsonl")
_RE_SECTION = re.compile(r"^##\s+(\S+)\s*$")
_RE_NOTE = re.compile(r"^Note\s*:\s*(.*)$")


def build_sheet(
    questions: list[dict[str, Any]],
    answers: list[dict[str, Any]],
    titre: str = "M2",
) -> str:
    """Construit la fiche Markdown de notation humaine à l'aveugle dans l'ordre des questions.

    Entrée : questions (list[dict] avec id, question, answer, needs) ;
    answers (list[dict] avec qid et reponse uniquement exploités) ; titre (str,
    défaut "M2", affiché entre parenthèses dans le titre de la fiche).
    Comment : vérifie que les ensembles de qid des deux listes coïncident sans doublon,
    ajoute un en-tête court rappelant le barème (juste / partiel / faux) et la consigne,
    puis formate chaque question sans exposer sources, n_appels, usage, trace_ids ni
    contexte_couvre_ancres.
    Sortie : texte Markdown complet prêt à écrire sur disque.
    Piège : lève ValueError si un qid manque, diffère ou apparaît en double.
    """
    q_ids = [str(q["id"]) for q in questions]
    a_by_qid: dict[str, dict[str, Any]] = {}
    for row in answers:
        qid = str(row["qid"])
        if qid in a_by_qid:
            raise ValueError(f"Doublon dans answers pour le qid {qid}.")
        a_by_qid[qid] = row

    if len(q_ids) != len(set(q_ids)) or set(q_ids) != set(a_by_qid):
        raise ValueError("Les identifiants qid de questions et answers diffèrent.")

    lines: list[str] = [
        f"# Fiche de notation humaine à l'aveugle ({titre})",
        "",
        "Barème : `juste` / `partiel` / `faux`.",
        "Consigne : une note par question, commentaire facultatif.",
    ]

    for question in questions:
        qid = str(question["id"])
        answer_row = a_by_qid[qid]
        needs = question.get("needs") or []
        if needs:
            passages_lines = [
                f"- p.{n.get('page', '?')} : {n.get('anchor', '')}" for n in needs
            ]
        else:
            passages_lines = ["- (aucun passage spécifié)"]

        lines.extend(
            [
                "",
                f"## {qid}",
                "",
                f"Question : {question['question']}",
                "",
                f"Réponse attendue : {question['answer']}",
                "",
                "Passages :",
                *passages_lines,
                "",
                f"Réponse de l'agent : {answer_row['reponse']}",
                "",
                "Note : ",
                "Commentaire : ",
            ]
        )

    return "\n".join(lines) + "\n"


def parse_sheet(text: str) -> dict[str, str | None]:
    """Lit les notes humaines saisies dans une fiche de calibration Markdown.

    Entrée : text (str), contenu complet du fichier Markdown de calibration.
    Comment : repère chaque section `## <qid>`, extrait la ligne `Note : ...`,
    normalise la casse et les espaces, associe None si la ligne est vide, sinon vérifie
    l'appartenance au barème (juste, partiel, faux).
    Sortie : dict[str, str | None] ordonné par apparition des sections dans la fiche.
    Piège : lève ValueError en citant le qid si une note est hors barème ou si une
    section ne contient pas de ligne `Note :`.
    """
    notes: dict[str, str | None] = {}
    current_qid: str | None = None
    saw_note = False

    def _finalize_section() -> None:
        if current_qid is not None and not saw_note:
            raise ValueError(f"Ligne 'Note :' absente pour {current_qid}.")

    for line in text.splitlines():
        sec_match = _RE_SECTION.match(line)
        if sec_match:
            _finalize_section()
            current_qid = sec_match.group(1)
            if current_qid in notes:
                raise ValueError(f"Section en double pour {current_qid}.")
            saw_note = False
            continue

        if current_qid is None:
            continue

        note_match = _RE_NOTE.match(line)
        if note_match:
            if saw_note:
                raise ValueError(f"Plusieurs lignes 'Note :' pour {current_qid}.")
            raw = note_match.group(1).strip().lower()
            if not raw:
                notes[current_qid] = None
            elif raw in VALID_NOTES:
                notes[current_qid] = raw
            else:
                raise ValueError(
                    f"Note hors barème pour {current_qid} : {raw!r} "
                    "(attendu : juste, partiel ou faux)."
                )
            saw_note = True

    _finalize_section()
    return notes


def write_sheet(
    out_path: Path,
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    answers_path: Path = DEFAULT_ANSWERS_PATH,
    qids: list[str] | None = None,
    titre: str = "M2",
) -> int:
    """Écrit la fiche à l'aveugle sur disque sans jamais écraser un fichier existant.

    Entrée : out_path (Path) cible ; questions_path (Path) ; answers_path (Path) ;
    qids (list[str] | None, sous-ensemble optionnel à retenir dans l'ordre de
    questions_path) ; titre (str, défaut "M2").
    Comment : vérifie d'abord si out_path existe (refus code 1 sans écriture), charge
    questions_path (JSON) et answers_path (JSONL), filtre éventuellement selon qids,
    construit la fiche via build_sheet, crée les dossiers parents si besoin et écrit
    le fichier en UTF-8.
    Sortie : code de sortie entier (0 si écrit, 1 si le fichier cible existe déjà).
    Piège : lève ValueError en citant les qid inconnus si qids contient un identifiant
    absent de questions_path.
    """
    if out_path.exists():
        print(f"Refus d'écraser le fichier existant : {out_path}", file=sys.stderr)
        return 1

    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    answers = [
        json.loads(line)
        for line in Path(answers_path).read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if qids is not None:
        known_qids = {str(q["id"]) for q in questions}
        unknown_qids = [qid for qid in qids if qid not in known_qids]
        if unknown_qids:
            raise ValueError(
                f"Identifiants qid inconnus dans {questions_path} : {', '.join(unknown_qids)}."
            )
        wanted = set(qids)
        questions = [q for q in questions if str(q["id"]) in wanted]
        answers = [a for a in answers if str(a["qid"]) in wanted]

    sheet = build_sheet(questions, answers, titre=titre)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(sheet, encoding="utf-8")
    print(f"Fiche écrite : {out_path} ({len(questions)} questions).")
    return 0


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.calibration."""
    parser = argparse.ArgumentParser(
        description="Génère la fiche de notation humaine à l'aveugle (M3b)."
    )
    parser.add_argument(
        "--write",
        type=Path,
        required=True,
        help="Chemin du fichier Markdown à générer (refuse d'écraser s'il existe)",
    )
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS_PATH)
    parser.add_argument(
        "--qids",
        type=str,
        default=None,
        help="Liste optionnelle de qid séparés par des virgules à inclure.",
    )
    parser.add_argument(
        "--titre",
        type=str,
        default="M2",
        help="Titre affiché entre parenthèses dans l'en-tête (défaut : M2).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.calibration.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : analyse les options CLI (--write, --questions, --answers, --qids,
    --titre) et délègue à write_sheet.
    Sortie : code de sortie entier (0 si écrit, 1 si fichier existant).
    """
    args = _parse_args(argv)
    qids = (
        [item.strip() for item in args.qids.split(",") if item.strip()]
        if args.qids is not None
        else None
    )
    return write_sheet(
        out_path=args.write,
        questions_path=args.questions,
        answers_path=args.answers,
        qids=qids,
        titre=args.titre,
    )


if __name__ == "__main__":
    sys.exit(main())
