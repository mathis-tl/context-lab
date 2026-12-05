"""Mesure outillée de l'accord entre notes humaines et notes du juge (M3c).

Usage :
python -m lab.agreement \
    --sheet data/eval/calibration-m2.md \
    --judge data/eval/judge-m2-notes.jsonl \
    --out data/eval/accord-m2.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from lab.calibration import VALID_NOTES, parse_sheet

LABELS: tuple[str, ...] = ("juste", "partiel", "faux")
_LABEL_INDEX: dict[str, int] = {label: idx for idx, label in enumerate(LABELS)}

DEFAULT_SHEET_PATH = Path("data/eval/calibration-m2.md")
DEFAULT_JUDGE_PATH = Path("data/eval/judge-m2-notes.jsonl")
DEFAULT_OUT_PATH = Path("data/eval/accord-m2.json")


def load_judge_notes(path: Path | str) -> dict[str, str | None]:
    """Charge les notes du juge depuis un fichier JSONL.

    Entrée : path (Path | str), chemin du fichier JSONL contenant au moins `qid` et `note`.
    Comment : lit chaque ligne non vide, normalise la note en minuscules si présente,
    vérifie qu'elle appartient à VALID_NOTES (ou vaut None) et conserve l'association.
    Sortie : dict[str, str | None] indexé par identifiant de question `qid`.
    Piège : lève ValueError en citant le qid si une note non nulle est hors barème
    ou si un qid apparaît en double.
    """
    notes: dict[str, str | None] = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row["qid"])
        if qid in notes:
            raise ValueError(f"Doublon de qid dans les notes du juge : {qid}.")
        raw_note = row.get("note")
        if raw_note is None:
            notes[qid] = None
            continue
        normalized = str(raw_note).strip().lower()
        if normalized not in VALID_NOTES:
            raise ValueError(
                f"Note du juge hors barème pour {qid} : {raw_note!r} "
                "(attendu : juste, partiel, faux ou null)."
            )
        notes[qid] = normalized
    return notes


def align(
    human: dict[str, str | None],
    judge: dict[str, str | None],
) -> tuple[list[str], list[str]]:
    """Aligne les identifiants notés des deux côtés et isole les exclusions.

    Entrée : human et judge (dict[str, str | None]), notes indexées par qid.
    Comment : parcourt l'union triée des qid ; retient dans `communes` ceux qui ont
    une note non nulle des deux côtés, et place dans `exclues` ceux absents ou None
    d'au moins un côté.
    Sortie : tuple (communes, exclues) de listes de qid triées par ordre lexicographique.
    """
    all_qids = sorted(set(human) | set(judge))
    communes: list[str] = []
    exclues: list[str] = []
    for qid in all_qids:
        if human.get(qid) is not None and judge.get(qid) is not None:
            communes.append(qid)
        else:
            exclues.append(qid)
    return communes, exclues


def confusion(
    human: dict[str, str | None],
    judge: dict[str, str | None],
    qids: list[str],
) -> list[list[int]]:
    """Construit la matrice de confusion 3×3 humain (lignes) × juge (colonnes).

    Entrée : human, judge (dict[str, str | None]) et qids (list[str]) à compter.
    Comment : initialise une matrice 3×3 à zéro dans l'ordre LABELS (juste, partiel,
    faux), puis incrémente matrix[idx_humain][idx_juge] pour chaque qid.
    Sortie : list[list[int]] de dimension 3×3.
    Piège : lève ValueError si un qid est absent ou vaut None, ou si une note sort
    de LABELS.
    """
    size = len(LABELS)
    matrix = [[0] * size for _ in range(size)]
    for qid in qids:
        h_note = human.get(qid)
        j_note = judge.get(qid)
        if h_note not in _LABEL_INDEX or j_note not in _LABEL_INDEX:
            raise ValueError(
                f"Note invalide ou manquante pour {qid} : humain={h_note!r}, juge={j_note!r}."
            )
        matrix[_LABEL_INDEX[h_note]][_LABEL_INDEX[j_note]] += 1
    return matrix


def cohen_kappa(matrix: list[list[int]], weights: str | None = None) -> float:
    """Calcule le kappa de Cohen simple ou pondéré linéaire sur une matrice carrée.

    Entrée : matrix (list[list[int]]) carrée K×K ; weights (None ou "linear").
    Comment : calcule l'accord observé p_o et l'accord attendu par hasard p_e avec
    poids w_ij = 1 (i == j) ou 0 sinon pour weights=None, et w_ij = 1 - |i - j| / (K - 1)
    pour weights="linear" (ex. sur K=3 : identique 1, voisin 0,5, opposé 0), puis
    renvoie (p_o - p_e) / (1 - p_e).
    Sortie : float dans [-1.0, 1.0].
    Piège : lève ValueError si matrix est vide/non carrée, si weights est inconnu,
    ou si p_e == 1.0 (une seule classe des deux côtés, division par zéro).
    """
    if weights not in (None, "linear"):
        raise ValueError(f"Pondération inconnue : {weights!r} (attendu : None ou 'linear').")
    size = len(matrix)
    if size == 0 or any(len(row) != size for row in matrix):
        raise ValueError("La matrice doit être carrée et non vide.")

    total = sum(sum(row) for row in matrix)
    if total == 0:
        raise ValueError("La matrice est vide (effectif total nul).")

    row_sums = [sum(row) for row in matrix]
    col_sums = [sum(matrix[i][j] for i in range(size)) for j in range(size)]

    def _weight(i: int, j: int) -> float:
        if weights is None:
            return 1.0 if i == j else 0.0
        if size == 1:
            return 1.0
        return 1.0 - abs(i - j) / (size - 1)

    p_o = sum(_weight(i, j) * matrix[i][j] for i in range(size) for j in range(size)) / total
    p_e = sum(
        _weight(i, j) * row_sums[i] * col_sums[j]
        for i in range(size)
        for j in range(size)
    ) / (total * total)

    if p_e == 1.0 or (1.0 - p_e) == 0.0:
        raise ValueError(
            "Kappa indéfini : l'accord attendu par hasard vaut 1 (une seule classe)."
        )
    return (p_o - p_e) / (1.0 - p_e)


def disagreements(
    human: dict[str, str | None],
    judge: dict[str, str | None],
    qids: list[str],
) -> list[dict[str, str]]:
    """Liste les questions où la note humaine et celle du juge diffèrent.

    Entrée : human, judge (dict[str, str | None]) et qids (list[str]) comparés.
    Comment : parcourt qids dans l'ordre et collecte {"qid", "humain", "juge"} dès
    que les deux notes non nulles diffèrent.
    Sortie : list[dict[str, str]] triée selon l'ordre de qids.
    """
    diffs: list[dict[str, str]] = []
    for qid in qids:
        h_note = human.get(qid)
        j_note = judge.get(qid)
        if h_note is not None and j_note is not None and h_note != j_note:
            diffs.append({"qid": qid, "humain": h_note, "juge": j_note})
    return diffs


def compute_agreement_report(
    sheet_path: Path | str,
    judge_path: Path | str,
) -> dict[str, Any]:
    """Calcule le rapport complet d'accord juge / humain et arrondit les flottants à 3 décimales.

    Entrée : sheet_path (fiche Markdown humaine) et judge_path (JSONL des notes du juge).
    Comment : charge les deux sources, aligne les qids, construit la matrice 3×3,
    calcule accord brut, kappa simple et kappa pondéré linéaire, puis les désaccords.
    Sortie : dict prêt à sérialiser en JSON.
    """
    human = parse_sheet(Path(sheet_path).read_text(encoding="utf-8"))
    judge = load_judge_notes(judge_path)
    communes, exclues = align(human, judge)
    matrix = confusion(human, judge, communes)
    total = len(communes)
    accord_brut = sum(matrix[i][i] for i in range(len(LABELS))) / total
    kappa = cohen_kappa(matrix, weights=None)
    kappa_lineaire = cohen_kappa(matrix, weights="linear")
    desaccords = disagreements(human, judge, communes)

    return {
        "n_communes": total,
        "exclues": exclues,
        "matrice": matrix,
        "labels": list(LABELS),
        "accord_brut": round(accord_brut, 3),
        "kappa": round(kappa, 3),
        "kappa_lineaire": round(kappa_lineaire, 3),
        "desaccords": desaccords,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.agreement."""
    parser = argparse.ArgumentParser(
        description="Mesure l'accord entre la fiche humaine et les notes du juge (M3c)."
    )
    parser.add_argument("--sheet", type=Path, default=DEFAULT_SHEET_PATH)
    parser.add_argument("--judge", type=Path, default=DEFAULT_JUDGE_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.agreement.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : calcule le rapport d'accord, écrit le JSON dans --out et affiche
    un résumé concis d'au plus 10 lignes.
    Sortie : code de sortie entier (0 en cas de succès).
    """
    args = _parse_args(argv)
    report = compute_agreement_report(args.sheet, args.judge)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    excl_str = ", ".join(report["exclues"]) if report["exclues"] else "aucune"
    diff_str = (
        ", ".join(f"{d['qid']} ({d['humain']} vs {d['juge']})" for d in report["desaccords"])
        if report["desaccords"]
        else "aucun"
    )
    print(f"Accord juge/humain : {report['n_communes']} communes (exclues : {excl_str})")
    print(f"Labels : {report['labels']} | Matrice : {report['matrice']}")
    print(
        f"Accord brut : {report['accord_brut']:.3f} | "
        f"Kappa : {report['kappa']:.3f} | "
        f"Kappa linéaire : {report['kappa_lineaire']:.3f}"
    )
    print(f"Désaccords ({len(report['desaccords'])}) : {diff_str}")
    print(f"Rapport écrit : {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
