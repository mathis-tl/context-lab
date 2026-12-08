"""Rapport comparatif qualité / tokens des politiques de contexte M5 sans appel réseau.

Usage :
  python -m lab.policy_report --notes PATH --answers PATH [--out data/eval/m5-policies.json] [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from lab.ablation_report import (
    _NOTE_RANK,
    DEFAULT_M3_NOTES_PATH,
    DEFAULT_QUESTIONS_PATH,
    _delta_direction,
    _empty_direction_counts,
    _load_ablation_notes,
    load_judge_notes,
)

POLICIES: tuple[str, ...] = ("top-3", "top-5", "oracle")
DEFAULT_NOTES_PATH = Path("results/ablation-judge/notes.jsonl")
DEFAULT_ANSWERS_PATH = Path("results/ablation/ablation-answers.jsonl")
DEFAULT_IMPORTANCE_PATH = Path("data/eval/m4-chunk-importance.json")
DEFAULT_M4_NOTES_PATH = Path("data/eval/m4-ablation-notes.jsonl")
DEFAULT_M4_ANSWERS_PATH = Path("data/eval/m4-ablation-answers.jsonl")
DEFAULT_OUT_PATH = Path("data/eval/m5-policies.json")
_RETIRES_PREFIX = "chunk-"


def _load_policy_answers(
    answers_path: Path,
    valid_qids: set[str],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Charge et valide les réponses M5 indexées par (qid, variante).

    Entrée : answers_path (Path JSONL) ; valid_qids (set[str]) des questions attendues.
    Comment : lit chaque ligne non vide, refuse les qid inconnus et les doublons de couple
    (qid, variante).
    Sortie : dict[(qid, variante), row].
    Piège : lève ValueError en citant le couple ou le qid sur toute anomalie.
    """
    answers: dict[tuple[str, str], dict[str, Any]] = {}
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row["qid"])
        variante = str(row["variante"])
        if qid not in valid_qids:
            raise ValueError(f"Question inconnue dans les réponses M5 : {qid}.")
        pair = (qid, variante)
        if pair in answers:
            raise ValueError(f"Couple (qid, variante) en double dans les réponses : {pair}.")
        answers[pair] = row
    return answers


def _compute_metrics(
    *,
    qids: list[str],
    stable_by_qid: dict[str, bool],
    m3_notes: dict[str, str],
    rep_notes: dict[str, tuple[str, str]],
    tokens_chunks: int,
    tokens_prompt_moyen: float,
) -> dict[str, Any]:
    """Calcule les métriques qualité/tokens d'une politique ou de la référence complet.

    Entrée : qids (list[str]) ; stable_by_qid (dict[str, bool]) ; m3_notes (dict[str, str]) ;
    rep_notes (dict[str, tuple[str, str]]) des notes (rep-1, rep-2) ; tokens_chunks (int) ;
    tokens_prompt_moyen (float).
    Comment : calcule rang_moyen (sur toutes les questions et sur stables, moyenne des 2 rep),
    vs_m3 (baisse/egal/hausse par répétition, sur toutes et sur stables) et accord_rep.
    Sortie : dict structuré avec tokens_chunks, tokens_prompt_moyen, rang_moyen, vs_m3, accord_rep.
    """
    nb_total = len(qids)
    nb_stables = sum(1 for qid in qids if stable_by_qid[qid])
    sum_ranks_all = 0
    sum_ranks_stable = 0
    accord_rep = 0
    vs_m3 = {
        "rep_1": {"toutes": _empty_direction_counts(), "stables": _empty_direction_counts()},
        "rep_2": {"toutes": _empty_direction_counts(), "stables": _empty_direction_counts()},
    }

    for qid in qids:
        r1, r2 = rep_notes[qid]
        ref_rank = _NOTE_RANK[m3_notes[qid]]
        rank1 = _NOTE_RANK[r1]
        rank2 = _NOTE_RANK[r2]
        is_stable = stable_by_qid[qid]

        sum_ranks_all += rank1 + rank2
        if is_stable:
            sum_ranks_stable += rank1 + rank2
        if r1 == r2:
            accord_rep += 1

        for rep_key, rank in (("rep_1", rank1), ("rep_2", rank2)):
            direction = _delta_direction(rank - ref_rank)
            vs_m3[rep_key]["toutes"][direction] += 1
            if is_stable:
                vs_m3[rep_key]["stables"][direction] += 1

    return {
        "tokens_chunks": tokens_chunks,
        "tokens_prompt_moyen": tokens_prompt_moyen,
        "rang_moyen": {
            "toutes": round(sum_ranks_all / (2 * nb_total), 4) if nb_total else 0.0,
            "stables": round(sum_ranks_stable / (2 * nb_stables), 4) if nb_stables else 0.0,
        },
        "vs_m3": vs_m3,
        "accord_rep": accord_rep,
    }


def _retired_chunk_ids(
    qid: str,
    variante: str,
    retires: Any,
    known_chunk_ids: set[str],
) -> set[str]:
    """Valide le champ retires d'une réponse politique et extrait les chunk_id retirés."""
    if not isinstance(retires, list):
        raise TypeError(f"Champ retires invalide pour ({qid}, {variante}) : {retires!r}.")
    retired_ids: set[str] = set()
    for item in retires:
        seg_id = str(item)
        if not seg_id.startswith(_RETIRES_PREFIX):
            raise ValueError(f"Segment retiré invalide pour ({qid}, {variante}) : {seg_id!r}.")
        cid = seg_id[len(_RETIRES_PREFIX) :]
        if cid not in known_chunk_ids:
            raise ValueError(f"Chunk inconnu dans retires pour ({qid}, {variante}) : {cid!r}.")
        retired_ids.add(cid)
    return retired_ids


def _load_complet_m4(
    *,
    qids: list[str],
    m4_notes_path: Path | str,
    m4_answers_path: Path | str,
) -> tuple[dict[str, tuple[str, str]], float]:
    """Charge les notes rep-1/rep-2 M4 et le nombre moyen de tokens du prompt complet.

    Entrée : qids (list[str]) ; m4_notes_path, m4_answers_path (Path | str obligatoires).
    Comment : vérifie la présence des deux fichiers, exige rep-1 et rep-2 pour chaque qid
    dans les notes M4 et une ligne rep-1 avec tokens_est pour chaque qid dans les réponses M4.
    Sortie : tuple (rep_notes par qid, tokens_prompt_moyen arrondi à 2 décimales).
    Piège : lève ValueError (sans repli silencieux) si un fichier ou une ligne manque.
    """
    notes_p = Path(m4_notes_path)
    answers_p = Path(m4_answers_path)
    if not notes_p.exists():
        raise ValueError(f"Fichier de notes M4 absent : {notes_p}.")
    if not answers_p.exists():
        raise ValueError(f"Fichier de réponses M4 absent : {answers_p}.")

    m4_notes = _load_ablation_notes(notes_p)
    rep_notes: dict[str, tuple[str, str]] = {}
    for qid in qids:
        if (qid, "rep-1") not in m4_notes or (qid, "rep-2") not in m4_notes:
            raise ValueError(f"Notes M4 rep-1/rep-2 manquantes pour {qid}.")
        rep_notes[qid] = (m4_notes[(qid, "rep-1")], m4_notes[(qid, "rep-2")])

    valid_qids = set(qids)
    tok_by_qid: dict[str, int] = {}
    for line in answers_p.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row.get("qid", ""))
        if str(row.get("variante")) == "rep-1" and qid in valid_qids:
            tok_by_qid[qid] = int(row["tokens_est"])

    for qid in qids:
        if qid not in tok_by_qid:
            raise ValueError(f"Réponse M4 rep-1 manquante pour {qid} dans {answers_p}.")

    tokens_prompt_moyen = round(sum(tok_by_qid[qid] for qid in qids) / len(qids), 2)
    return rep_notes, tokens_prompt_moyen


def compute_policy_report(
    notes_path: Path | str = DEFAULT_NOTES_PATH,
    answers_path: Path | str = DEFAULT_ANSWERS_PATH,
    m3_notes_path: Path | str = DEFAULT_M3_NOTES_PATH,
    importance_path: Path | str = DEFAULT_IMPORTANCE_PATH,
    questions_path: Path | str = DEFAULT_QUESTIONS_PATH,
    m4_notes_path: Path | str = DEFAULT_M4_NOTES_PATH,
    m4_answers_path: Path | str = DEFAULT_M4_ANSWERS_PATH,
    politiques: Sequence[str] = POLICIES,
) -> dict[str, Any]:
    """Calcule le rapport qualité / tokens comparant complet et une liste de politiques.

    Entrée : chemins vers notes M5 (JSONL), réponses M5 (JSONL), notes M3 (JSONL),
    importance M4c2 (JSON), questions M3 (JSON), notes M4 (JSONL), réponses M4 (JSONL) et
    politiques (Sequence[str], défaut POLICIES = ('top-3', 'top-5', 'oracle')).
    Comment : valide doublons, barème, qid connus et complétude (2 * N lignes par politique,
    soit 60 pour 30 questions) ; calcule pour complet et chaque politique tokens_chunks,
    tokens_prompt_moyen, rang_moyen (toutes et stables), vs_m3 par répétition et accord_rep.
    Sortie : dict structuré prêt à sérialiser dans data/eval/m5-policies.json.
    Piège : lève ValueError sur doublon, note nulle/hors barème, qid inconnu ou ligne manquante.
    """
    q_path = Path(questions_path)
    questions_data = json.loads(q_path.read_text(encoding="utf-8"))
    qids = [str(q["id"]) for q in questions_data]
    valid_qids = set(qids)

    raw_m3 = load_judge_notes(m3_notes_path)
    m3_notes: dict[str, str] = {}
    for qid in qids:
        note = raw_m3.get(qid)
        if note is None:
            raise ValueError(f"Note de référence M3 absente ou nulle pour {qid}.")
        m3_notes[qid] = note

    importance = json.loads(Path(importance_path).read_text(encoding="utf-8"))
    imp_questions: dict[str, dict[str, Any]] = importance["questions"]
    for qid in qids:
        if qid not in imp_questions:
            raise ValueError(f"Importance absente pour {qid}.")

    notes = _load_ablation_notes(Path(notes_path))
    for qid, _ in notes:
        if qid not in valid_qids:
            raise ValueError(f"Question inconnue dans les notes M5 : {qid}.")

    answers = _load_policy_answers(Path(answers_path), valid_qids)

    expected_per_policy = 2 * len(qids)
    expected_variants = {f"{pol}-rep-{rep}" for pol in politiques for rep in (1, 2)}
    for qid, variante in set(notes) | set(answers):
        if variante not in expected_variants:
            raise ValueError(f"Variante inattendue pour ({qid}, {variante}).")

    for pol in politiques:
        notes_pol = [(q, v) for q, v in notes if v.startswith(f"{pol}-rep-")]
        answers_pol = [(q, v) for q, v in answers if v.startswith(f"{pol}-rep-")]
        if len(notes_pol) != expected_per_policy or len(answers_pol) != expected_per_policy:
            raise ValueError(
                f"Politique {pol!r} incomplète : {len(notes_pol)} notes et "
                f"{len(answers_pol)} réponses (attendu : {expected_per_policy})."
            )
        for qid in qids:
            for rep in (1, 2):
                pair = (qid, f"{pol}-rep-{rep}")
                if pair not in notes:
                    raise ValueError(f"Note M5 manquante pour le couple {pair}.")
                if pair not in answers:
                    raise ValueError(f"Réponse M5 manquante pour le couple {pair}.")

    stable_by_qid = {qid: bool(imp_questions[qid]["stable"]) for qid in qids}
    instables = sorted(qid for qid in qids if not stable_by_qid[qid])

    complet_tokens_chunks = sum(
        int(chunk["tokens"]) for qid in qids for chunk in imp_questions[qid]["chunks"]
    )
    complet_rep_notes, complet_prompt_moyen = _load_complet_m4(
        qids=qids,
        m4_notes_path=m4_notes_path,
        m4_answers_path=m4_answers_path,
    )
    complet_entry = _compute_metrics(
        qids=qids,
        stable_by_qid=stable_by_qid,
        m3_notes=m3_notes,
        rep_notes=complet_rep_notes,
        tokens_chunks=complet_tokens_chunks,
        tokens_prompt_moyen=complet_prompt_moyen,
    )
    nb_stables = sum(1 for qid in qids if stable_by_qid[qid])
    complet_entry["rang_moyen"]["m3"] = {
        "toutes": round(sum(_NOTE_RANK[m3_notes[q]] for q in qids) / len(qids), 4) if qids else 0.0,
        "stables": (
            round(
                sum(_NOTE_RANK[m3_notes[q]] for q in qids if stable_by_qid[q]) / nb_stables,
                4,
            )
            if nb_stables
            else 0.0
        ),
    }

    politiques_out: dict[str, dict[str, Any]] = {}
    for pol in politiques:
        tokens_chunks = 0
        prompt_tokens_sum = 0
        rep_notes: dict[str, tuple[str, str]] = {}

        for qid in qids:
            imp_chunks = imp_questions[qid]["chunks"]
            known_cids = {str(c["chunk_id"]) for c in imp_chunks}
            row1 = answers[(qid, f"{pol}-rep-1")]
            row2 = answers[(qid, f"{pol}-rep-2")]
            ret1 = _retired_chunk_ids(qid, f"{pol}-rep-1", row1.get("retires"), known_cids)
            ret2 = _retired_chunk_ids(qid, f"{pol}-rep-2", row2.get("retires"), known_cids)
            if ret1 != ret2:
                raise ValueError(f"Retires différents entre rep-1 et rep-2 pour ({qid}, {pol}).")

            tokens_chunks += sum(
                int(c["tokens"]) for c in imp_chunks if str(c["chunk_id"]) not in ret1
            )
            prompt_tokens_sum += int(row1["tokens_est"]) + int(row2["tokens_est"])
            rep_notes[qid] = (notes[(qid, f"{pol}-rep-1")], notes[(qid, f"{pol}-rep-2")])

        prompt_moyen = round(prompt_tokens_sum / (2 * len(qids)), 2) if qids else 0.0
        politiques_out[pol] = _compute_metrics(
            qids=qids,
            stable_by_qid=stable_by_qid,
            m3_notes=m3_notes,
            rep_notes=rep_notes,
            tokens_chunks=tokens_chunks,
            tokens_prompt_moyen=prompt_moyen,
        )

    return {
        "nb_questions": len(qids),
        "nb_stables": nb_stables,
        "questions_instables": instables,
        "complet": complet_entry,
        "politiques": politiques_out,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.policy_report."""
    parser = argparse.ArgumentParser(
        description="Calcule le rapport comparatif des politiques de contexte M5."
    )
    parser.add_argument("--notes", type=Path, default=DEFAULT_NOTES_PATH)
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS_PATH)
    parser.add_argument("--m3-notes", type=Path, default=DEFAULT_M3_NOTES_PATH)
    parser.add_argument("--importance", type=Path, default=DEFAULT_IMPORTANCE_PATH)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--m4-notes", type=Path, default=DEFAULT_M4_NOTES_PATH)
    parser.add_argument("--m4-answers", type=Path, default=DEFAULT_M4_ANSWERS_PATH)
    parser.add_argument("--politiques", default=",".join(POLICIES))
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Autorise l'écrasement du fichier de sortie s'il existe déjà.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.policy_report.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : refuse d'écraser --out existant sans --force (code 1), calcule le rapport
    via compute_policy_report et écrit le JSON indenté à 2 espaces.
    Sortie : code de sortie entier (0 en succès, 1 si --out existe sans --force).
    """
    args = _parse_args(argv)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        print(f"Refus : le fichier {out_path} existe déjà (utiliser --force).", file=sys.stderr)
        return 1

    politiques = tuple(part.strip() for part in args.politiques.split(",") if part.strip())
    report = compute_policy_report(
        notes_path=args.notes,
        answers_path=args.answers,
        m3_notes_path=args.m3_notes,
        importance_path=args.importance,
        questions_path=args.questions,
        m4_notes_path=args.m4_notes,
        m4_answers_path=args.m4_answers,
        politiques=politiques,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Rapport politiques écrit : {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
