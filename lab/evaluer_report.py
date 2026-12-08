"""Rapport comparatif des politiques de contexte pour l'étape evaluer M5c (0 appel LLM).

Usage :
  python -m lab.evaluer_report --answers PATH [--out data/eval/m5-evaluer-policies.json] [--force]
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from lab.ablation import DEFAULT_EVALUER_CONTEXTS_PATH

EVALUER_POLICIES: tuple[str, ...] = ("ev-complet", "ev-top3", "ev-pert08", "ev-tronc400")
DEFAULT_ANSWERS_PATH = Path("results/ablation/ablation-answers.jsonl")
DEFAULT_OUT_PATH = Path("data/eval/m5-evaluer-policies.json")


def _load_evaluer_answers(
    answers_path: Path,
    valid_keys: set[str],
    expected_variants: set[str],
) -> dict[tuple[str, str], dict[str, Any]]:
    """Charge et valide les lignes de réponses evaluer indexées par (clé, variante).

    Entrée : answers_path (Path JSONL) ; valid_keys (set[str]) des contextes de rang 1-2 ;
    expected_variants (set[str]) des noms de variantes attendus.
    Comment : lit chaque ligne non vide, refuse les clés inconnues, variantes inattendues,
    valeurs de 'assez' non booléennes/nulles et doublons de couple (clé, variante).
    Sortie : dict[(key, variante), row].
    Piège : lève ValueError en citant la clé ou le couple sur toute anomalie.
    """
    answers: dict[tuple[str, str], dict[str, Any]] = {}
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        row = json.loads(line)
        key = str(row["qid"])
        variante = str(row["variante"])
        if key not in valid_keys:
            raise ValueError(f"Clé inconnue dans les réponses evaluer : {key}.")
        if variante not in expected_variants:
            raise ValueError(f"Variante inattendue pour ({key}, {variante}).")
        pair = (key, variante)
        if pair in answers:
            raise ValueError(f"Couple (clé, variante) en double dans les réponses : {pair}.")
        assez = row.get("assez")
        if assez is not None and not isinstance(assez, bool):
            raise ValueError(f"Champ 'assez' invalide pour {pair} : {assez!r}.")
        answers[pair] = row
    return answers


def _empty_vs_complet() -> dict[str, int]:
    """Renvoie un compteur vierge de comparaison contre ev-complet."""
    return {
        "egal": 0,
        "assez_au_lieu_de_chercher": 0,
        "chercher_au_lieu_de_assez": 0,
    }


def _row_decision(row: dict[str, Any]) -> bool | None:
    """Extrait la décision booléenne valide d'une ligne evaluer (None si erreur de parsing)."""
    if bool(row.get("parse_error")):
        return None
    assez = row.get("assez")
    return assez if isinstance(assez, bool) else None


def _compute_subset_metrics(
    *,
    keys: list[str],
    pol: str,
    answers: dict[tuple[str, str], dict[str, Any]],
    target_entries: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Calcule les métriques d'une variante evaluer sur un sous-ensemble de contextes.

    Entrée : keys (list[str]) ; pol (str, ex. 'ev-top3') ; answers (dict[(key, variante), row]) ;
    target_entries (dict[key, entry]) contenant decision_m3.
    Comment : calcule tokens_prompt_moyen, parse_errors, accord_rep, vs_m3 par répétition
    et vs_complet (egal, assez_au_lieu_de_chercher, chercher_au_lieu_de_assez) par répétition.
    Sortie : dict structuré des métriques du sous-ensemble.
    """
    prompt_tokens_sum = 0
    parse_errors = 0
    accord_rep = 0
    vs_m3 = {"rep_1": 0, "rep_2": 0}
    vs_complet = {"rep_1": _empty_vs_complet(), "rep_2": _empty_vs_complet()}

    for key in keys:
        decision_m3 = bool(target_entries[key]["decision_m3"])
        row1 = answers[(key, f"{pol}-rep-1")]
        row2 = answers[(key, f"{pol}-rep-2")]
        ref1 = answers[(key, "ev-complet-rep-1")]
        ref2 = answers[(key, "ev-complet-rep-2")]

        prompt_tokens_sum += int(row1["tokens_est"]) + int(row2["tokens_est"])
        d1 = _row_decision(row1)
        d2 = _row_decision(row2)
        if d1 is None:
            parse_errors += 1
        if d2 is None:
            parse_errors += 1
        if d1 is not None and d1 == d2:
            accord_rep += 1

        for rep_key, dec, ref_row in (
            ("rep_1", d1, ref1),
            ("rep_2", d2, ref2),
        ):
            if dec is not None and dec == decision_m3:
                vs_m3[rep_key] += 1
            ref_dec = _row_decision(ref_row)
            if dec is None or ref_dec is None:
                continue
            if dec == ref_dec:
                vs_complet[rep_key]["egal"] += 1
            elif dec and not ref_dec:
                vs_complet[rep_key]["assez_au_lieu_de_chercher"] += 1
            else:
                vs_complet[rep_key]["chercher_au_lieu_de_assez"] += 1

    nb = len(keys)
    return {
        "nb_contextes": nb,
        "tokens_prompt_moyen": round(prompt_tokens_sum / (2 * nb), 2) if nb else 0.0,
        "parse_errors": parse_errors,
        "accord_rep": accord_rep,
        "vs_m3": vs_m3,
        "vs_complet": vs_complet,
    }


def compute_evaluer_report(
    answers_path: Path | str = DEFAULT_ANSWERS_PATH,
    contexts_path: Path | str = DEFAULT_EVALUER_CONTEXTS_PATH,
    politiques: Sequence[str] = EVALUER_POLICIES,
) -> dict[str, Any]:
    """Calcule le rapport comparatif des politiques de contexte evaluer (rang 1 et 2).

    Entrée : answers_path (Path | str JSONL) ; contexts_path (Path | str JSON figé) ;
    politiques (Sequence[str], défaut EVALUER_POLICIES).
    Comment : sélectionne les entrées de rang_evaluer 1 ou 2, vérifie la complétude
    (2 * N lignes par variante, sans doublon ni clé inconnue) puis calcule les métriques
    globales et détaillées par rang_evaluer pour chaque politique.
    Sortie : dict prêt à sérialiser dans data/eval/m5-evaluer-policies.json.
    Piège : lève ValueError si ev-complet manque dans politiques, sur ligne manquante, doublon
    ou clé inconnue.
    """
    if "ev-complet" not in politiques:
        raise ValueError("La politique de référence 'ev-complet' est obligatoire.")

    contexts = json.loads(Path(contexts_path).read_text(encoding="utf-8"))
    target_entries = {
        key: entry
        for key, entry in sorted(contexts["questions"].items())
        if int(entry["rang_evaluer"]) in (1, 2)
    }
    keys = list(target_entries.keys())
    valid_keys = set(keys)
    expected_variants = {f"{pol}-rep-{rep}" for pol in politiques for rep in (1, 2)}

    answers = _load_evaluer_answers(Path(answers_path), valid_keys, expected_variants)

    expected_per_pol = 2 * len(keys)
    for pol in politiques:
        pol_count = sum(1 for _, var in answers if var.startswith(f"{pol}-rep-"))
        if pol_count != expected_per_pol:
            raise ValueError(
                f"Variante {pol!r} incomplète : {pol_count} lignes (attendu : {expected_per_pol})."
            )
        for key in keys:
            for rep in (1, 2):
                pair = (key, f"{pol}-rep-{rep}")
                if pair not in answers:
                    raise ValueError(f"Réponse manquante pour le couple {pair}.")

    keys_by_rang: dict[int, list[str]] = {}
    for key in keys:
        rang = int(target_entries[key]["rang_evaluer"])
        keys_by_rang.setdefault(rang, []).append(key)

    variantes_out: dict[str, dict[str, Any]] = {}
    for pol in politiques:
        metrics = _compute_subset_metrics(
            keys=keys,
            pol=pol,
            answers=answers,
            target_entries=target_entries,
        )
        metrics["par_rang"] = {
            str(rang): _compute_subset_metrics(
                keys=rang_keys,
                pol=pol,
                answers=answers,
                target_entries=target_entries,
            )
            for rang, rang_keys in sorted(keys_by_rang.items())
        }
        variantes_out[pol] = metrics

    return {
        "nb_contextes": len(keys),
        "par_rang": {str(rang): len(rang_keys) for rang, rang_keys in sorted(keys_by_rang.items())},
        "variantes": variantes_out,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.evaluer_report."""
    parser = argparse.ArgumentParser(
        description="Calcule le rapport comparatif des politiques evaluer M5c."
    )
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS_PATH)
    parser.add_argument("--contexts", type=Path, default=DEFAULT_EVALUER_CONTEXTS_PATH)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument(
        "--force",
        action="store_true",
        help="Autorise l'écrasement du fichier de sortie s'il existe déjà.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.evaluer_report.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : refuse d'écraser --out existant sans --force (code 1), calcule le rapport via
    compute_evaluer_report et écrit le JSON indenté à 2 espaces.
    Sortie : code de sortie entier (0 en succès, 1 si --out existe sans --force).
    """
    args = _parse_args(argv)
    out_path = Path(args.out)
    if out_path.exists() and not args.force:
        print(f"Refus : le fichier {out_path} existe déjà (utiliser --force).", file=sys.stderr)
        return 1

    report = compute_evaluer_report(
        answers_path=args.answers,
        contexts_path=args.contexts,
    )
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"Rapport evaluer écrit : {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
