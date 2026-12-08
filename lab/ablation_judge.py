"""Notation par le juge LLM des réponses d'ablation M4b (M4c).

Usage : python -m lab.ablation_judge --max-calls N --deadline-seconds S --out DIR [--cache PATH] [--model ID] [--answers PATH] [--questions PATH]
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent.llm import (
    CachedLLMClient,
    LLMCallError,
    MaxCallsReached,
    build_llm_params,
    check_llm_budget,
    compute_llm_cache_key,
    load_llm_cache,
    print_budget_plan,
)
from lab.ablation import DEFAULT_QUESTIONS_M3_PATH, NIVEAUX_M4, NIVEAUX_ORDRE
from lab.judge_probe import (
    JUDGE_PROMPT_VERSION,
    VALID_NOTES,
    _sanitize_text,
    build_judge_config,
    build_judge_prompt,
    make_recording_send,
    parse_note,
)
from lab.quota_probe import Reponse
from rag.embeddings import DeadlineReached

DEFAULT_JUDGE_MODEL = "gemma-4-26b-a4b-it"
DEFAULT_M4_ANSWERS_PATH = Path("data/eval/m4-ablation-answers.jsonl")
DEFAULT_OUT_DIR = Path("results/ablation-judge")
DEFAULT_CACHE_PATH = Path(".cache/judge-m4.json")
DEFAULT_MAX_CALLS = 200
DEFAULT_DEADLINE_SECONDS = 660.0

_NIVEAUX_RANK = {niv: idx for idx, niv in enumerate(NIVEAUX_ORDRE)}


def _load_and_order_answers(
    answers_path: Path,
    questions_by_qid: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Charge toutes les réponses d'ablation, vérifie l'unicité et applique l'ordre figé.

    Entrée : answers_path (Path JSONL) ; questions_by_qid (dict[str, dict]) des questions M3.
    Comment : lit chaque ligne non vide, refuse un qid absent de questions_by_qid ou un couple
    (qid, variante) en double, puis trie par niveau (bruit, groupe, chunk), qid et ordre
    d'apparition dans le fichier.
    Sortie : list[dict] des lignes ordonnées prêtes pour la notation.
    Piège : lève ValueError avant tout appel si une question est inconnue ou un couple dupliqué.
    """
    indexed_rows: list[tuple[int, dict[str, Any]]] = []
    seen_pairs: set[tuple[str, str]] = set()

    for idx, line in enumerate(answers_path.read_text(encoding="utf-8").splitlines()):
        if not line.strip():
            continue
        row = json.loads(line)
        qid = str(row["qid"])
        variante = str(row["variante"])
        if qid not in questions_by_qid:
            raise ValueError(f"Question absente de {DEFAULT_QUESTIONS_M3_PATH} : {qid}")
        pair = (qid, variante)
        if pair in seen_pairs:
            raise ValueError(f"Couple (qid, variante) en double : ({qid}, {variante})")
        seen_pairs.add(pair)
        indexed_rows.append((idx, row))

    indexed_rows.sort(
        key=lambda item: (
            _NIVEAUX_RANK.get(str(item[1].get("niveau", "")), len(NIVEAUX_ORDRE)),
            str(item[1]["qid"]),
            item[0],
        )
    )
    return [row for _, row in indexed_rows]


def _build_ablation_summary(
    *,
    model: str,
    questions_path: Path,
    answers_path: Path,
    modele_absent: bool,
    attempts: list[dict[str, Any]],
    couples_total: int,
    couples_notes: int,
    couples_en_echec: int,
    couples_restants: int,
    prompts_distincts: int,
    lisibles_200: int,
    reponses_200: int,
    notes_counts: dict[str, int],
    notes_par_niveau: dict[str, dict[str, int]],
    client: CachedLLMClient,
) -> dict[str, Any]:
    """Assemble le dictionnaire summary.json pour la notation des ablations M4."""
    statuts = {"200": 0, "503": 0, "429": 0, "0": 0, "autres": 0}
    tokens = {"entree": 0, "sortie": 0, "total": 0, "raisonnement": 0}
    latencies: list[float] = []

    for attempt in attempts:
        code = str(attempt["status"])
        if code in statuts:
            statuts[code] += 1
        else:
            statuts["autres"] += 1
        latencies.append(float(attempt["latency_ms"]))
        usage = attempt.get("usage")
        if isinstance(usage, dict):
            tokens["entree"] += int(usage.get("entree", 0))
            tokens["sortie"] += int(usage.get("sortie", 0))
            tokens["total"] += int(usage.get("total", 0))
            tokens["raisonnement"] += int(usage.get("raisonnement", 0))

    return {
        "model": model,
        "questions": str(questions_path),
        "answers": str(answers_path),
        "prompt_version": JUDGE_PROMPT_VERSION,
        "modele_absent": modele_absent,
        "tentatives": len(attempts),
        "statuts": statuts,
        "latence_ms_mediane": round(statistics.median(latencies), 1) if latencies else None,
        "latence_ms_max": round(max(latencies), 1) if latencies else None,
        "couples_total": couples_total,
        "couples_notes": couples_notes,
        "couples_en_echec": couples_en_echec,
        "couples_restants": couples_restants,
        "prompts_distincts": prompts_distincts,
        "json_lisible": {
            "lisibles": lisibles_200,
            "reponses_200": reponses_200,
            "taux": round(lisibles_200 / reponses_200, 4) if reponses_200 else None,
        },
        "notes": dict(notes_counts),
        "notes_par_niveau": {niv: dict(counts) for niv, counts in notes_par_niveau.items()},
        "tokens": tokens,
        "calls_made": client.calls_made,
        "cache_hits": client.cache_hits,
    }


def run_ablation_judge(
    *,
    model: str = DEFAULT_JUDGE_MODEL,
    max_calls: int = DEFAULT_MAX_CALLS,
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
    out_dir: Path = DEFAULT_OUT_DIR,
    cache_path: Path = DEFAULT_CACHE_PATH,
    questions_path: Path = DEFAULT_QUESTIONS_M3_PATH,
    answers_path: Path = DEFAULT_M4_ANSWERS_PATH,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    send: Callable[[str, str, bytes | None], Reponse] | None = None,
    env: dict[str, str] | None = None,
) -> int:
    """Note par le juge calibré les réponses d'ablation avec déduplication et budget borné.

    Entrée : model (str) ; max_calls (int) ; deadline_seconds (float) ; out_dir (Path) ;
    cache_path (Path) ; questions_path et answers_path (Path) ; clock, sleep, send, env
    (injectables pour les tests sans réseau).
    Comment : 1) charge questions et réponses, vérifie unicité et ordonne par niveau, qid,
    fichier ; 2) construit build_judge_prompt pour chaque couple et compte les prompts distincts
    absents du cache ; 3) affiche le plan (calls distincts et caractères ÷ 4) et refuse
    (code 2, 0 appel, aucun fichier écrit) si check_llm_budget échoue ; 4) exécute via
    CachedLLMClient et make_recording_send, gère 404/LLMCallError et DeadlineReached/MaxCallsReached
    (code 3) ; 5) écrit notes.jsonl et summary.json même sur arrêt anticipé.
    Sortie : code entier (0 fini ou modèle absent 404, 2 budget refusé, 3 échéance ou plafond).
    Piège : lève ValueError si un qid est inconnu ou si un couple (qid, variante) est dupliqué.
    """
    clk = clock or time.monotonic
    deadline = clk() + deadline_seconds if deadline_seconds is not None else None
    env_map = os.environ if env is None else env
    resolved_cache = Path(cache_path)

    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    questions_by_qid = {str(q["id"]): q for q in questions}
    rows = _load_and_order_answers(Path(answers_path), questions_by_qid)

    config = build_judge_config(model)
    params = build_llm_params(config)

    items: list[tuple[str, str, str, str]] = []
    for row in rows:
        qid = str(row["qid"])
        variante = str(row["variante"])
        niveau = str(row["niveau"])
        prompt = build_judge_prompt(questions_by_qid[qid], str(row["reponse"]))
        items.append((qid, variante, niveau, prompt))

    existing_cache = load_llm_cache(resolved_cache)
    uncached_by_key: dict[str, str] = {}
    distinct_keys: set[str] = set()
    for _, _, _, prompt in items:
        key = compute_llm_cache_key(config["provider"], config["model"], params, prompt)
        distinct_keys.add(key)
        if key not in existing_cache and key not in uncached_by_key:
            uncached_by_key[key] = prompt

    planned_calls = len(uncached_by_key)
    est_prompt_tokens = sum(len(prompt) for prompt in uncached_by_key.values()) // 4

    print_budget_plan(planned_calls, max_calls)
    print(
        f"Plan juge ablation ({model}) : calls={planned_calls}, "
        f"estimated_tokens={est_prompt_tokens}, max_calls={max_calls}"
    )
    if not check_llm_budget(planned_calls, max_calls):
        print("Refus : appels prévus > --max-calls. Aucun appel envoyé.")
        return 2

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    calls_path = out_path / "calls.jsonl"
    notes_path = out_path / "notes.jsonl"

    attempts: list[dict[str, Any]] = []
    current_qid: dict[str, str | None] = {"qid": None}
    recording_send = make_recording_send(
        model=model,
        calls_path=calls_path,
        clock=clk,
        current_qid=current_qid,
        attempts=attempts,
        secret_env=config["secret_env"],
        env=env_map,
        inner_send=send,
    )
    client = CachedLLMClient(
        config=config,
        cache_path=resolved_cache,
        max_calls=max_calls,
        deadline=deadline,
        clock=clk,
        sleep=sleep,
        send=recording_send,
        env=env_map,
    )

    secret = env_map.get(config["secret_env"], "")
    exit_code = 0
    modele_absent = False
    processed = 0
    couples_notes = 0
    couples_en_echec = 0
    lisibles_200 = 0
    reponses_200 = 0
    notes_counts = {note: 0 for note in sorted(VALID_NOTES)}
    notes_par_niveau: dict[str, dict[str, int]] = {
        niv: {"juste": 0, "partiel": 0, "faux": 0} for niv in NIVEAUX_M4
    }

    try:
        with open(notes_path, "w", encoding="utf-8") as notes_handle:
            for qid, variante, niveau, prompt in items:
                current_qid["qid"] = f"{qid}:{variante}"
                try:
                    res = client.generate(prompt)
                except (DeadlineReached, MaxCallsReached):
                    exit_code = 3
                    break
                except LLMCallError as exc:
                    err_row = {
                        "qid": qid,
                        "variante": variante,
                        "niveau": niveau,
                        "note": None,
                        "echec": f"{exc.classe} {exc.status}",
                    }
                    notes_handle.write(json.dumps(err_row, ensure_ascii=False) + "\n")
                    notes_handle.flush()
                    couples_en_echec += 1
                    processed += 1
                    if exc.status == 404:
                        modele_absent = True
                        break
                    continue

                processed += 1
                parsed = parse_note(res.text)
                if not res.from_cache:
                    reponses_200 += 1
                    if parsed is not None:
                        lisibles_200 += 1
                if parsed is not None:
                    couples_notes += 1
                    note_val = parsed["note"]
                    notes_counts[note_val] = notes_counts.get(note_val, 0) + 1
                    level_counts = notes_par_niveau.setdefault(
                        niveau, {"juste": 0, "partiel": 0, "faux": 0}
                    )
                    level_counts[note_val] = level_counts.get(note_val, 0) + 1

                justification = (
                    _sanitize_text(parsed["justification"], secret) if parsed else None
                )
                note_row = {
                    "qid": qid,
                    "variante": variante,
                    "niveau": niveau,
                    "note": parsed["note"] if parsed else None,
                    "justification": justification,
                    "texte_brut": _sanitize_text(res.text, secret)[:500],
                    "from_cache": res.from_cache,
                }
                notes_handle.write(json.dumps(note_row, ensure_ascii=False) + "\n")
                notes_handle.flush()
    finally:
        summary = _build_ablation_summary(
            model=model,
            questions_path=Path(questions_path),
            answers_path=Path(answers_path),
            modele_absent=modele_absent,
            attempts=attempts,
            couples_total=len(items),
            couples_notes=couples_notes,
            couples_en_echec=couples_en_echec,
            couples_restants=max(0, len(items) - processed),
            prompts_distincts=len(distinct_keys),
            lisibles_200=lisibles_200,
            reponses_200=reponses_200,
            notes_counts=notes_counts,
            notes_par_niveau=notes_par_niveau,
            client=client,
        )
        (out_path / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return exit_code


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.ablation_judge."""
    parser = argparse.ArgumentParser(
        description="Notation par le juge Gemma 4 des réponses d'ablation M4b."
    )
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    parser.add_argument("--deadline-seconds", type=float, default=DEFAULT_DEADLINE_SECONDS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--cache", type=Path, default=DEFAULT_CACHE_PATH)
    parser.add_argument("--model", default=DEFAULT_JUDGE_MODEL)
    parser.add_argument("--answers", type=Path, default=DEFAULT_M4_ANSWERS_PATH)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_M3_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.ablation_judge.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : analyse les options de ligne de commande et exécute run_ablation_judge.
    Sortie : code de sortie entier (0, 2 ou 3).
    """
    args = _parse_args(argv)
    return run_ablation_judge(
        model=args.model,
        max_calls=args.max_calls,
        deadline_seconds=args.deadline_seconds,
        out_dir=args.out,
        cache_path=args.cache,
        questions_path=args.questions,
        answers_path=args.answers,
    )


if __name__ == "__main__":
    sys.exit(main())
