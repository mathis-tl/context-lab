"""Sonde du juge LLM (Gemma 4) sur les réponses figées (M2 ou M3).

Usage : python -m lab.judge_probe --model <id> --max-calls N --deadline-seconds S --out DIR [--cache PATH] [--questions PATH] [--answers PATH]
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

from agent.config import AGENT_LLM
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
from lab.quota_probe import Reponse, extract_tokens, transport_gemini
from rag.embeddings import DeadlineReached

JUDGE_PROMPT_VERSION = "v0-min"
VALID_NOTES = frozenset({"juste", "partiel", "faux"})
DEFAULT_QUESTIONS_PATH = Path("data/questions.json")
DEFAULT_ANSWERS_PATH = Path("data/eval/m2-answers.jsonl")
DEFAULT_OUT_DIR = Path("results/judge-probe")
DEFAULT_MAX_CALLS = 200
DEFAULT_DEADLINE_SECONDS = 780.0


def build_judge_config(model: str) -> dict[str, Any]:
    """Construit la configuration du juge LLM dans le même format que AGENT_LLM.

    Entrée : model (str non vide), identifiant du modèle Gemma 4 à sonder.
    Comment : reprend url_base d'AGENT_LLM et fixe les paramètres du juge
    (gemini, GEMINI_API_KEY, rpm=25, rpd=14400, temperature=0.0, max_output_tokens=1024,
    thinking_level='minimal', retry_backoffs=(1.0,) * 8).
    Sortie : dict de configuration compatible avec CachedLLMClient.
    """
    return {
        "provider": "gemini",
        "model": model,
        "url_base": AGENT_LLM["url_base"],
        "secret_env": "GEMINI_API_KEY",
        "rpm": 25,
        "rpd": 14400,
        "temperature": 0.0,
        "max_output_tokens": 1024,
        "thinking_level": "minimal",
        "retry_backoffs": (1.0,) * 8,
    }


def build_judge_prompt(question: dict[str, Any], agent_answer: str) -> str:
    """Construit le prompt de notation provisoire (version v0) pour une question.

    Entrée : question (dict issu de data/questions*.json avec question, answer, needs) ;
    agent_answer (str), réponse produite par l'agent sur les réponses figées (M2 ou M3).
    Comment : assemble la question, la réponse attendue, les passages nécessaires
    (page et ancre) et la réponse de l'agent, puis demande uniquement le JSON de note.
    Sortie : prompt texte complet envoyé au modèle juge.
    """
    needs = question.get("needs") or []
    passages = "\n".join(
        f"- p.{n.get('page', '?')} : {n.get('anchor', '')}" for n in needs
    )
    if not passages:
        passages = "- (aucun passage spécifié)"
    return (
        "Tu es un évaluateur strict des Lois du Jeu du football.\n"
        "Compare la réponse de l'agent à la réponse attendue et aux passages nécessaires.\n"
        'Réponds uniquement par le JSON suivant : '
        '{"note": "juste"|"partiel"|"faux", "justification": "<une phrase>"}\n\n'
        f"Question : {question['question']}\n"
        f"Réponse attendue : {question['answer']}\n"
        f"Passages nécessaires :\n{passages}\n"
        f"Réponse de l'agent : {agent_answer}\n"
    )


def parse_note(text: str) -> dict[str, str] | None:
    """Extrait la note depuis le dernier objet JSON valide présent dans text.

    Entrée : text (str), texte brut renvoyé par le modèle (raisonnement possible avant le JSON).
    Comment : parcourt text de gauche à droite avec json.JSONDecoder.raw_decode sur chaque
    accolade ouvrante hors objets déjà décodés, conserve le dernier dict valide et vérifie
    que sa clé « note » vaut juste, partiel ou faux.
    Sortie : dict {"note": str, "justification": str} ou None si absent, invalide ou hors barème.
    Piège : les accolades internes aux chaînes JSON ne sont pas retraitées grâce à l'avancement
    de l'index à la fin de chaque objet décodé.
    """
    decoder = json.JSONDecoder()
    last_obj: dict[str, Any] | None = None
    idx = 0
    length = len(text)
    while idx < length:
        pos = text.find("{", idx)
        if pos == -1:
            break
        try:
            obj, end = decoder.raw_decode(text, pos)
        except json.JSONDecodeError:
            idx = pos + 1
            continue
        if isinstance(obj, dict):
            last_obj = obj
        idx = end

    if last_obj is None:
        return None
    note = last_obj.get("note")
    if not isinstance(note, str) or note not in VALID_NOTES:
        return None
    justification = last_obj.get("justification", "")
    return {
        "note": note,
        "justification": justification if isinstance(justification, str) else str(justification),
    }


def _sanitize_text(value: str, secret: str) -> str:
    """Masque toute occurrence du secret API dans une chaîne."""
    return value.replace(secret, "***") if secret else value


def _extract_attempt_metadata(
    body: str, status: int, secret: str
) -> tuple[int, dict[str, int] | None, str | None]:
    """Lit n_parts_thought, usage et error.status depuis un corps de réponse Gemini."""
    n_parts_thought = 0
    error_status: str | None = None
    if body:
        try:
            data = json.loads(body)
        except ValueError:
            data = None
        if isinstance(data, dict):
            candidates = data.get("candidates")
            if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict):
                parts = candidates[0].get("content", {}).get("parts", [])
                if isinstance(parts, list):
                    n_parts_thought = sum(
                        1 for part in parts if isinstance(part, dict) and part.get("thought") is True
                    )
            err = data.get("error")
            if isinstance(err, dict) and err.get("status") is not None:
                error_status = _sanitize_text(str(err["status"]), secret)
    usage = extract_tokens(body) if 200 <= status < 300 else None
    return n_parts_thought, usage, error_status


def make_recording_send(
    model: str,
    calls_path: Path,
    clock: Callable[[], float],
    current_qid: dict[str, str | None],
    attempts: list[dict[str, Any]],
    secret_env: str,
    env: dict[str, str],
    inner_send: Callable[[str, str, bytes | None], Reponse] | None = None,
) -> Callable[[str, str, bytes | None], Reponse]:
    """Construit un transport qui enveloppe transport_gemini et journalise chaque tentative.

    Entrée : model (str) ; calls_path (Path vers DIR/calls.jsonl) ; clock injectable ;
    current_qid (dict mutable portant la clé 'qid' courante) ; attempts (liste accumulatrice) ;
    secret_env et env (résolution paresseuse de la clé) ; inner_send (transport injecté optionnel).
    Comment : mesure la latence autour de l'envoi réel, extrait n_parts_thought, usage via
    extract_tokens et error.status, puis ajoute une ligne à calls.jsonl sans jamais écrire
    la clé ni le corps complet.
    Sortie : fonction send(methode, url, corps) -> Reponse.
    """
    transport_ref: list[Callable[[str, str, bytes | None], Reponse] | None] = [inner_send]

    def _recording_send(methode: str, url: str, corps: bytes | None) -> Reponse:
        secret = env.get(secret_env, "")
        if transport_ref[0] is None:
            if not secret:
                raise RuntimeError(f"Secret {secret_env} absent de l'environnement.")
            transport_ref[0] = transport_gemini(secret)

        start = clock()
        rep = transport_ref[0](methode, url, corps)
        latency_ms = round((clock() - start) * 1000, 1)

        n_parts_thought, usage, error_status = _extract_attempt_metadata(
            rep.corps, rep.status, secret
        )
        entry = {
            "model": model,
            "qid": current_qid.get("qid"),
            "status": rep.status,
            "latency_ms": latency_ms,
            "n_parts_thought": n_parts_thought,
            "usage": usage,
            "error_status": error_status,
        }
        attempts.append(entry)
        calls_path.parent.mkdir(parents=True, exist_ok=True)
        with open(calls_path, "a", encoding="utf-8") as handle:
            handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
            handle.flush()
        return rep

    return _recording_send


def _load_answers_by_qid(answers_path: Path) -> dict[str, dict[str, Any]]:
    """Charge les réponses figées (M2 ou M3) indexées par qid."""
    answers: dict[str, dict[str, Any]] = {}
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            row = json.loads(line)
            answers[str(row["qid"])] = row
    return answers


def _build_summary(
    *,
    model: str,
    questions_path: Path,
    modele_absent: bool,
    attempts: list[dict[str, Any]],
    questions_notees: int,
    questions_en_echec: int,
    questions_restantes: int,
    lisibles_200: int,
    reponses_200: int,
    notes_counts: dict[str, int],
    client: CachedLLMClient,
) -> dict[str, Any]:
    """Assemble le dictionnaire summary.json à partir des compteurs et tentatives du run."""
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
        "prompt_version": JUDGE_PROMPT_VERSION,
        "modele_absent": modele_absent,
        "tentatives": len(attempts),
        "statuts": statuts,
        "latence_ms_mediane": round(statistics.median(latencies), 1) if latencies else None,
        "latence_ms_max": round(max(latencies), 1) if latencies else None,
        "questions_notees": questions_notees,
        "questions_en_echec": questions_en_echec,
        "questions_restantes": questions_restantes,
        "json_lisible": {
            "lisibles": lisibles_200,
            "reponses_200": reponses_200,
            "taux": round(lisibles_200 / reponses_200, 4) if reponses_200 else None,
        },
        "notes": dict(notes_counts),
        "tokens": tokens,
        "calls_made": client.calls_made,
        "cache_hits": client.cache_hits,
    }


def run_judge_probe(
    *,
    model: str,
    max_calls: int = DEFAULT_MAX_CALLS,
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
    out_dir: Path = DEFAULT_OUT_DIR,
    cache_path: Path | None = None,
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    answers_path: Path = DEFAULT_ANSWERS_PATH,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    send: Callable[[str, str, bytes | None], Reponse] | None = None,
    env: dict[str, str] | None = None,
) -> int:
    """Exécute la sonde du juge LLM sur les questions et réponses figées (M2 ou M3).

    Entrée : model (str) ; max_calls (int) ; deadline_seconds (float) ; out_dir (Path) ;
    cache_path (Path | None, défaut .cache/judge-<model>.json) ; questions_path et answers_path ;
    clock, sleep, send, env (injectables pour les tests sans réseau).
    Comment : 1) vérifie la complétude des réponses puis construit les prompts et compte ceux
    absents du cache ; 2) affiche le plan avec print_budget_plan et les tokens estimés
    (caractères ÷ 4), puis refuse (code 2) si check_llm_budget échoue ; 3) boucle sur les
    questions avec CachedLLMClient et un send enregistreur ; 4) gère LLMCallError (arrêt sur 404
    avec modele_absent=True), DeadlineReached et MaxCallsReached (code 3) ; 5) écrit notes.jsonl
    et summary.json même sur arrêt anticipé.
    Sortie : code de sortie entier (0 fin normale ou modèle absent 404, 2 budget refusé,
    3 échéance ou plafond atteint).
    """
    clk = clock or time.monotonic
    deadline = clk() + deadline_seconds if deadline_seconds is not None else None
    env_map = os.environ if env is None else env
    resolved_cache = Path(cache_path) if cache_path is not None else Path(f".cache/judge-{model}.json")

    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    answers = _load_answers_by_qid(Path(answers_path))
    missing_qids = [str(q["id"]) for q in questions if str(q["id"]) not in answers]
    if missing_qids:
        shown = ", ".join(missing_qids[:5])
        suffix = f" (+{len(missing_qids) - 5} autres)" if len(missing_qids) > 5 else ""
        raise ValueError(f"Réponses manquantes pour les questions : {shown}{suffix}")

    config = build_judge_config(model)
    params = build_llm_params(config)

    items: list[tuple[str, str]] = []
    for question in questions:
        qid = str(question["id"])
        answer_row = answers[qid]
        items.append((qid, build_judge_prompt(question, str(answer_row["reponse"]))))

    existing_cache = load_llm_cache(resolved_cache)
    uncached_prompts = [
        prompt
        for _, prompt in items
        if compute_llm_cache_key(config["provider"], config["model"], params, prompt)
        not in existing_cache
    ]
    planned_calls = len(uncached_prompts)
    est_prompt_tokens = sum(len(prompt) for prompt in uncached_prompts) // 4

    print_budget_plan(planned_calls, max_calls)
    print(
        f"Plan juge ({model}) : calls={planned_calls}, "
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
    questions_notees = 0
    questions_en_echec = 0
    lisibles_200 = 0
    reponses_200 = 0
    notes_counts = {"juste": 0, "partiel": 0, "faux": 0}

    try:
        with open(notes_path, "w", encoding="utf-8") as notes_handle:
            for qid, prompt in items:
                current_qid["qid"] = qid
                try:
                    res = client.generate(prompt)
                except (DeadlineReached, MaxCallsReached):
                    exit_code = 3
                    break
                except LLMCallError as exc:
                    err_row = {
                        "qid": qid,
                        "note": None,
                        "echec": f"{exc.classe} {exc.status}",
                    }
                    notes_handle.write(json.dumps(err_row, ensure_ascii=False) + "\n")
                    notes_handle.flush()
                    questions_en_echec += 1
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
                    questions_notees += 1
                    notes_counts[parsed["note"]] += 1

                note_row = {
                    "qid": qid,
                    "note": parsed["note"] if parsed else None,
                    "justification": parsed["justification"] if parsed else None,
                    "texte_brut": _sanitize_text(res.text, secret)[:500],
                    "from_cache": res.from_cache,
                }
                notes_handle.write(json.dumps(note_row, ensure_ascii=False) + "\n")
                notes_handle.flush()
    finally:
        summary = _build_summary(
            model=model,
            questions_path=Path(questions_path),
            modele_absent=modele_absent,
            attempts=attempts,
            questions_notees=questions_notees,
            questions_en_echec=questions_en_echec,
            questions_restantes=max(0, len(items) - processed),
            lisibles_200=lisibles_200,
            reponses_200=reponses_200,
            notes_counts=notes_counts,
            client=client,
        )
        (out_path / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return exit_code


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.judge_probe."""
    parser = argparse.ArgumentParser(
        description="Sonde du juge Gemma 4 sur les réponses figées (M2 ou M3)."
    )
    parser.add_argument("--model", required=True, help="Identifiant du modèle juge à sonder")
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    parser.add_argument("--deadline-seconds", type=float, default=DEFAULT_DEADLINE_SECONDS)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument("--cache", type=Path, default=None)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--answers", type=Path, default=DEFAULT_ANSWERS_PATH)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.judge_probe.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : analyse les options de ligne de commande et exécute run_judge_probe.
    Sortie : code de sortie entier (0, 2 ou 3).
    """
    args = _parse_args(argv)
    return run_judge_probe(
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
