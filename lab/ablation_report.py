"""Calcul de l'importance de chaque chunk comparée au bruit et aux distracteurs (M4c2).

Usage :
python -m lab.ablation_report --out data/eval/m4-chunk-importance.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from lab.agreement import load_judge_notes
from lab.calibration import VALID_NOTES

DEFAULT_NOTES_PATH = Path("data/eval/m4-ablation-notes.jsonl")
DEFAULT_ANSWERS_PATH = Path("data/eval/m4-ablation-answers.jsonl")
DEFAULT_M3_NOTES_PATH = Path("data/eval/judge-m3-notes.jsonl")
DEFAULT_QUESTIONS_PATH = Path("data/questions-m3.json")
DEFAULT_OUT_PATH = Path("data/eval/m4-chunk-importance.json")

_NOTE_RANK: dict[str, int] = {"faux": 0, "partiel": 1, "juste": 2}
_CHUNK_PREFIX = "sans-chunk-"
_RETIRES_PREFIX = "chunk-"


def _empty_direction_counts() -> dict[str, int]:
    """Renvoie un compteur vierge {baisse, egal, hausse}."""
    return {"baisse": 0, "egal": 0, "hausse": 0}


def _delta_direction(delta: int) -> str:
    """Convertit un écart de rang entier en libellé baisse, egal ou hausse."""
    if delta < 0:
        return "baisse"
    if delta > 0:
        return "hausse"
    return "egal"


def _chunk_statut(delta: int, stable: bool) -> str:
    """Détermine le statut d'un retrait de chunk selon la stabilité et le delta."""
    if not stable:
        return "non_concluant"
    if delta < 0:
        return "utile"
    if delta > 0:
        return "genant"
    return "neutre"


def _load_ablation_notes(notes_path: Path) -> dict[tuple[str, str], str]:
    """Charge et valide les notes du juge d'ablation indexées par (qid, variante).

    Entrée : notes_path (Path), chemin du fichier JSONL des notes M4c1.
    Comment : lit chaque ligne non vide, refuse les doublons de couple (qid, variante),
    les notes absentes/nulles et les notes hors barème {juste, partiel, faux}.
    Sortie : dict[(qid, variante), note] normalisé en minuscules.
    Piège : lève ValueError en citant le couple fautif à la première anomalie.
    """
    notes: dict[tuple[str, str], str] = {}
    for line in notes_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row["qid"])
        variante = str(row["variante"])
        pair = (qid, variante)
        if pair in notes:
            raise ValueError(f"Couple (qid, variante) en double dans les notes : {pair}.")
        raw_note = row.get("note")
        if raw_note is None:
            raise ValueError(f"Note nulle ou absente pour le couple {pair}.")
        normalized = str(raw_note).strip().lower()
        if normalized not in VALID_NOTES:
            raise ValueError(
                f"Note hors barème pour le couple {pair} : {raw_note!r} "
                "(attendu : juste, partiel ou faux)."
            )
        notes[pair] = normalized
    return notes


def _validate_chunk_retires(qid: str, variante: str, retires: Any) -> None:
    """Vérifie qu'une variante chunk retire exactement l'identifiant correspondant.

    Entrée : qid (str), variante (str) et retires (champ brut du JSONL de réponses).
    Comment : impose le préfixe 'sans-chunk-', une liste d'un seul élément et l'égalité
    retires[0] == 'chunk-' + variante[len('sans-chunk-'):].
    Sortie : None.
    Piège : lève ValueError en citant le couple (qid, variante) si l'invariant échoue.
    """
    pair = (qid, variante)
    if not variante.startswith(_CHUNK_PREFIX):
        raise ValueError(f"Nom de variante chunk invalide pour le couple {pair}.")
    expected = _RETIRES_PREFIX + variante[len(_CHUNK_PREFIX) :]
    if not isinstance(retires, list) or len(retires) != 1 or retires[0] != expected:
        raise ValueError(
            f"Champ retires incohérent pour le couple {pair} : "
            f"{retires!r} (attendu : [{expected!r}])."
        )


def _load_and_validate_answers(
    answers_path: Path,
    notes: dict[tuple[str, str], str],
) -> dict[str, list[dict[str, Any]]]:
    """Charge les réponses d'ablation, vérifie leur note associée et l'invariant retires.

    Entrée : answers_path (Path JSONL) ; notes (dict[(qid, variante), note]).
    Comment : vérifie l'unicité de chaque couple (qid, variante), l'existence d'une note
    associée et la cohérence du champ retires pour les lignes de niveau 'chunk', tout en
    conservant l'ordre d'apparition par question.
    Sortie : dict[qid, list[dict]] regroupant les lignes de réponses par question.
    Piège : lève ValueError en citant le couple si doublon, note absente ou retires invalide.
    """
    by_qid: dict[str, list[dict[str, Any]]] = {}
    seen_pairs: set[tuple[str, str]] = set()
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row["qid"])
        variante = str(row["variante"])
        pair = (qid, variante)
        if pair in seen_pairs:
            raise ValueError(f"Couple (qid, variante) en double dans les réponses : {pair}.")
        seen_pairs.add(pair)
        if pair not in notes:
            raise ValueError(f"Couple sans note dans les réponses : {pair}.")
        if row.get("niveau") == "chunk":
            _validate_chunk_retires(qid, variante, row.get("retires"))
        by_qid.setdefault(qid, []).append(row)
    return by_qid


def _get_required_variant(
    by_variante: dict[str, dict[str, Any]],
    qid: str,
    variante: str,
) -> dict[str, Any]:
    """Récupère une variante obligatoire pour une question ou lève ValueError."""
    row = by_variante.get(variante)
    if row is None:
        raise ValueError(f"Variante obligatoire absente pour le couple ({qid!r}, {variante!r}).")
    return row


def compute_chunk_importance(
    notes_path: Path | str = DEFAULT_NOTES_PATH,
    answers_path: Path | str = DEFAULT_ANSWERS_PATH,
    m3_notes_path: Path | str = DEFAULT_M3_NOTES_PATH,
    questions_path: Path | str = DEFAULT_QUESTIONS_PATH,
) -> dict[str, Any]:
    """Calcule l'importance de chaque chunk, le bruit de répétition et l'effet des distracteurs.

    Entrée : chemins vers notes M4c1 (JSONL), réponses M4b (JSONL), notes M3 (JSONL) et
    questions M3 (JSON).
    Comment : valide toutes les entrées, classe chaque question (stable si M3 == rep-1 == rep-2),
    calcule delta = rang(variante) - rang(M3) et le statut de chaque retrait de chunk
    (ex. 187 retraits stables et 6/187 = 0,0321 de taux de changement aléatoire estimé),
    puis agrège par question, par chunk_id, sur le bruit et sur les distracteurs.
    Sortie : dict structuré avec les 4 clés 'questions', 'chunks', 'bruit' et 'resume'.
    Piège : lève ValueError en citant le couple ou le qid sur toute donnée incohérente ou absente.
    """
    questions_data = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    m3_notes = load_judge_notes(m3_notes_path)
    notes = _load_ablation_notes(Path(notes_path))
    answers_by_qid = _load_and_validate_answers(Path(answers_path), notes)

    questions_out: dict[str, dict[str, Any]] = {}
    chunks_acc: dict[str, dict[str, int]] = {}
    instables: list[str] = []
    rep_vs_m3 = _empty_direction_counts()
    chunk_stables = {"utile": 0, "neutre": 0, "genant": 0}
    chunk_toutes = _empty_direction_counts()
    groupe_stables = {
        "sans-chunks": _empty_direction_counts(),
        "sans-historique": _empty_direction_counts(),
    }
    distracteurs = {
        "stable_baisse": 0,
        "stable_egal": 0,
        "stable_hausse": 0,
        "instable_baisse": 0,
        "instable_egal": 0,
        "instable_hausse": 0,
    }
    tokens_chunks_stables = {"total": 0, "utile": 0, "neutre": 0, "genant": 0}

    for q in questions_data:
        qid = str(q["id"])
        ref_note = m3_notes.get(qid)
        if ref_note is None:
            raise ValueError(f"Note de référence M3 absente ou nulle pour {qid}.")

        q_rows = answers_by_qid.get(qid, [])
        by_variante = {str(row["variante"]): row for row in q_rows}
        rep1_row = _get_required_variant(by_variante, qid, "rep-1")
        _get_required_variant(by_variante, qid, "rep-2")
        _get_required_variant(by_variante, qid, "sans-chunks")
        _get_required_variant(by_variante, qid, "sans-historique")

        rep1_note = notes[(qid, "rep-1")]
        rep2_note = notes[(qid, "rep-2")]
        sans_chunks_note = notes[(qid, "sans-chunks")]
        sans_hist_note = notes[(qid, "sans-historique")]

        ref_rank = _NOTE_RANK[ref_note]
        for rep_note in (rep1_note, rep2_note):
            rep_vs_m3[_delta_direction(_NOTE_RANK[rep_note] - ref_rank)] += 1

        stable = ref_note == rep1_note == rep2_note
        if not stable:
            instables.append(qid)
        else:
            for grp_var, grp_note in (
                ("sans-chunks", sans_chunks_note),
                ("sans-historique", sans_hist_note),
            ):
                grp_dir = _delta_direction(_NOTE_RANK[grp_note] - ref_rank)
                groupe_stables[grp_var][grp_dir] += 1

        dist_info = q.get("distractor")
        dist_cid = str(dist_info["chunk_id"]) if isinstance(dist_info, dict) and "chunk_id" in dist_info else None
        rep1_tokens = int(rep1_row["tokens_est"])

        q_chunks: list[dict[str, Any]] = []
        for row in q_rows:
            if row.get("niveau") != "chunk":
                continue
            variante = str(row["variante"])
            chunk_id = variante[len(_CHUNK_PREFIX) :]
            delta = _NOTE_RANK[notes[(qid, variante)]] - ref_rank
            direction = _delta_direction(delta)
            statut = _chunk_statut(delta, stable)
            tokens = rep1_tokens - int(row["tokens_est"])
            is_dist = dist_cid is not None and chunk_id == dist_cid

            q_chunks.append(
                {
                    "chunk_id": chunk_id,
                    "delta": delta,
                    "statut": statut,
                    "tokens": tokens,
                    "distracteur": is_dist,
                }
            )

            c_entry = chunks_acc.setdefault(
                chunk_id,
                {
                    "occurrences": 0,
                    "utile": 0,
                    "neutre": 0,
                    "genant": 0,
                    "non_concluant": 0,
                    "tokens": tokens,
                },
            )
            c_entry["occurrences"] += 1
            c_entry[statut] += 1
            c_entry["tokens"] = max(c_entry["tokens"], tokens)

            chunk_toutes[direction] += 1
            if stable:
                chunk_stables[statut] += 1
                tokens_chunks_stables["total"] += tokens
                tokens_chunks_stables[statut] += tokens

            if is_dist:
                prefix = "stable" if stable else "instable"
                distracteurs[f"{prefix}_{direction}"] += 1

        questions_out[qid] = {
            "reference": ref_note,
            "stable": stable,
            "rep_1": rep1_note,
            "rep_2": rep2_note,
            "sans_chunks": sans_chunks_note,
            "sans_historique": sans_hist_note,
            "chunks": q_chunks,
        }

    chunks_out = {cid: chunks_acc[cid] for cid in sorted(chunks_acc)}
    hausses_chunk_stables = chunk_stables["genant"]
    baisses_distracteurs_stables = distracteurs["stable_baisse"]
    retraits_chunk_stables = sum(chunk_stables.values())
    taux_aleatoire = (
        round((hausses_chunk_stables + baisses_distracteurs_stables) / retraits_chunk_stables, 4)
        if retraits_chunk_stables > 0
        else 0.0
    )

    return {
        "questions": questions_out,
        "chunks": chunks_out,
        "bruit": {
            "questions_instables": sorted(instables),
            "rep_vs_m3": rep_vs_m3,
            "hausses_chunk_stables": hausses_chunk_stables,
            "baisses_distracteurs_stables": baisses_distracteurs_stables,
            "retraits_chunk_stables": retraits_chunk_stables,
            "taux_changement_aleatoire_estime": taux_aleatoire,
        },
        "resume": {
            "chunk_stables": chunk_stables,
            "chunk_toutes": chunk_toutes,
            "groupe_stables": groupe_stables,
            "distracteurs": distracteurs,
            "tokens_chunks_stables": tokens_chunks_stables,
        },
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.ablation_report."""
    parser = argparse.ArgumentParser(
        description="Calcule le rapport d'importance par chunk M4c2 sans appel réseau."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--notes", type=Path, default=DEFAULT_NOTES_PATH)
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS_PATH)
    parser.add_argument("--m3-notes", type=Path, default=DEFAULT_M3_NOTES_PATH)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Autorise l'écrasement du fichier de sortie s'il existe déjà.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.ablation_report.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : refuse d'écraser --out existant sans --force (code 1), calcule le rapport
    via compute_chunk_importance et écrit le JSON indenté à 2 espaces.
    Sortie : code de sortie entier (0 en succès, 1 si --out existe sans --force).
    """
    args = _parse_args(argv)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        print(f"Refus : le fichier {out_path} existe déjà (utiliser --force).", file=sys.stderr)
        return 1

    report = compute_chunk_importance(
        notes_path=args.notes,
        answers_path=args.answers,
        m3_notes_path=args.m3_notes,
        questions_path=args.questions,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    bruit = report["bruit"]
    stables = report["resume"]["chunk_stables"]
    stables_count = sum(1 for q in report["questions"].values() if q["stable"])
    print(
        f"Rapport écrit : {out_path} | "
        f"stables={stables_count}/{len(report['questions'])} | "
        f"chunks(utile/neutre/genant)={stables['utile']}/{stables['neutre']}/{stables['genant']} | "
        f"bruit={bruit['taux_changement_aleatoire_estime']:.4f}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
