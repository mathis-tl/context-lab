"""Exécuteur CLI de l'agent LangGraph avec reprise, budget et traces (M2)."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent.config import (
    AGENT_K,
    AGENT_LLM,
    AGENT_VARIANT,
    DEFAULT_AGENT_OUT_DIR,
    DEFAULT_DEADLINE_SECONDS,
    DEFAULT_INDEX_DIR,
    DEFAULT_LLM_CACHE_PATH,
    DEFAULT_MAX_CALLS,
    DEFAULT_VECTOR_CACHE_PATH,
    MAX_CALLS_PER_QUESTION,
    MAX_TOURS,
    POLITIQUES_CONTEXTE,
)
from agent.graph import build_agent_graph, run_question
from agent.llm import (
    CachedLLMClient,
    FakeLLM,
    LLMCallError,
    MaxCallsReached,
    check_llm_budget,
    print_budget_plan,
)
from lab.quota_probe import Reponse
from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    EMBEDDING_DIM,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
)
from rag.corpus import load_pages
from rag.embeddings import (
    DeadlineReached,
    FakeEmbedder,
    FastembedEmbedder,
    embed_in_batches,
    load_vector_cache,
    save_vector_cache,
)
from rag.eval_retrieval import chunk_hits_anchor
from rag.store import build_index


def _load_done_qids(answers_path: Path) -> set[str]:
    """Lit les identifiants des questions déjà terminées dans answers.jsonl."""
    if not answers_path.exists():
        return set()
    done: set[str] = set()
    for line in answers_path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            done.add(str(json.loads(line)["qid"]))
    return done


def _context_covers_anchors(chunks: list[dict[str, Any]], needs: list[dict[str, Any]]) -> bool:
    """Vérifie si toutes les ancres d'une question apparaissent dans les chunks récupérés."""
    if not needs:
        return True
    for need in needs:
        anchor = str(need.get("anchor", ""))
        if not any(chunk_hits_anchor(str(c["text"]), anchor) for c in chunks):
            return False
    return True


def _write_summary(
    out_dir: Path,
    client: CachedLLMClient,
    total_questions: int,
    done_count: int,
    politique: str = POLITIQUES_CONTEXTE[0],
) -> None:
    """Écrit summary.json dans out_dir avec les compteurs d'appels, tokens, politique et avancement."""
    out_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "politique": politique,
        "calls_made": client.calls_made,
        "cache_hits": client.cache_hits,
        "tokens": dict(client.total_usage),
        "questions_terminees": done_count,
        "questions_restantes": max(0, total_questions - done_count),
    }
    (out_dir / "summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def run_agent(
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    out_dir: Path = DEFAULT_AGENT_OUT_DIR,
    variant: str = AGENT_VARIANT,
    max_calls: int = DEFAULT_MAX_CALLS,
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
    limit: int | None = None,
    use_fake_embedder: bool = False,
    llm: FakeLLM | None = None,
    cache_path: Path = DEFAULT_LLM_CACHE_PATH,
    vector_cache_path: Path = DEFAULT_VECTOR_CACHE_PATH,
    index_dir: Path = DEFAULT_INDEX_DIR,
    pages_path: Path = DEFAULT_PAGES_PATH,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    send: Callable[[str, str, bytes | None], Reponse] | None = None,
    env: dict[str, str] | None = None,
    politique: str = POLITIQUES_CONTEXTE[0],
) -> int:
    """Exécute l'agent LangGraph sur un lot de questions avec reprise et traces.

    Entrée : questions_path (Path) ; out_dir (Path) ; variant (str) ; max_calls (int) ;
    deadline_seconds (float) ; limit (int | None) ; use_fake_embedder (bool) ;
    llm (FakeLLM optionnel) ; cache_path, vector_cache_path, index_dir, pages_path ;
    clock, sleep, send, env (injectables pour les tests) ; politique (str dans
    POLITIQUES_CONTEXTE, défaut 'aucune').
    Comment : 1) valide la politique et charge les questions déjà répondues pour reprendre sans
    doublon, en refusant toute variante autre que fixed-1600 si un distracteur est présent ;
    2) affiche et vérifie le budget ; 3) découpe les chunks, indexe par id, contrôle
    l'existence des chunk_id distracteurs et construit l'index sqlite-vec via cache
    vecteurs ; 4) exécute le graphe question par question (avec distracteur et politique)
    en écrivant answers.jsonl (avec distractor_id et distracteur_deja_recupere si
    applicable), errors.jsonl et traces/ ; 5) écrit summary.json (avec politique) et renvoie
    0 si tout est terminé, 2 si budget refusé, 3 sur échéance/plafond ou fin avec échec(s),
    4 sur erreur fatale ou 3 échecs consécutifs.
    Sortie : code de sortie entier (0, 2, 3 ou 4).
    Piège : lève ValueError avant tout appel LLM si politique est inconnue, si une question
    restante porte un distractor avec variant != "fixed-1600" ou si son chunk_id est absent.
    """
    if politique not in POLITIQUES_CONTEXTE:
        raise ValueError(
            f"Politique de contexte inconnue : {politique!r} (attendue dans {POLITIQUES_CONTEXTE})."
        )
    clk = clock or time.monotonic
    deadline = clk() + deadline_seconds if deadline_seconds is not None else None

    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
    if limit is not None:
        questions = questions[:limit]

    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    answers_path = out_dir / "answers.jsonl"
    done_qids = _load_done_qids(answers_path)
    remaining = [q for q in questions if q["id"] not in done_qids]

    if any(q.get("distractor") is not None for q in remaining) and variant != "fixed-1600":
        raise ValueError(
            f"Variante {variant!r} incompatible avec les distracteurs (fixed-1600 exigée)."
        )

    planned_calls = len(remaining) * MAX_CALLS_PER_QUESTION
    print_budget_plan(planned_calls, max_calls)
    if not check_llm_budget(planned_calls, max_calls):
        print("Refus : appels prévus > --max-calls. Aucun appel envoyé.")
        return 2

    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=max_calls,
        deadline=deadline,
        clock=clk,
        sleep=sleep,
        send=send,
        env=env,
        fake_llm=llm,
    )

    if not remaining:
        _write_summary(out_dir, client, len(questions), len(done_qids), politique=politique)
        return 0

    pages = load_pages(Path(pages_path))
    pages_by_num = {
        int(p["page"]): "\n".join(line["text"] for line in p["lines"]) for p in pages
    }
    chunks = make_chunks(pages, variant)
    chunks_by_id = {c["id"]: c for c in chunks}
    for q in remaining:
        dist_meta = q.get("distractor")
        if dist_meta is not None and dist_meta["chunk_id"] not in chunks_by_id:
            raise ValueError(
                f"Distracteur {dist_meta['chunk_id']!r} absent de l'index pour la question {q['id']}."
            )

    embedder: FakeEmbedder | FastembedEmbedder
    if use_fake_embedder:
        embedder = FakeEmbedder()
        dim = embedder.dim
    else:
        embedder = FastembedEmbedder(
            model_name=EMBEDDING_MODEL,
            max_tokens=EMBEDDING_MAX_TOKENS,
            query_prefix=EMBEDDING_QUERY_PREFIX,
            doc_prefix=EMBEDDING_DOC_PREFIX,
        )
        dim = EMBEDDING_DIM

    vec_cache = load_vector_cache(Path(vector_cache_path))
    try:
        vecs, _ = embed_in_batches(
            [c["embed_text"] for c in chunks],
            embedder,
            cache=vec_cache,
            prefix=embedder.doc_prefix,
            embed_fn=embedder.embed_documents,
            on_batch=lambda c: save_vector_cache(Path(vector_cache_path), c),
            deadline=deadline,
            clock=clk,
        )
    except DeadlineReached:
        _write_summary(out_dir, client, len(questions), len(done_qids), politique=politique)
        return 3

    window_vectors = [(c["id"], 0, v) for c, v in zip(chunks, vecs, strict=True)]
    db_path = build_index(Path(index_dir) / f"{variant}.sqlite", chunks, window_vectors, dim)

    graph = build_agent_graph(
        llm=client,
        embedder=embedder,
        db_path=db_path,
        pages_by_num=pages_by_num,
        traces_dir=out_dir / "traces",
        k=AGENT_K,
        max_tours=MAX_TOURS,
        vector_cache=vec_cache,
        politique=politique,
    )

    errors_path = out_dir / "errors.jsonl"
    exit_code = 0
    consecutive_failures = 0
    had_failure = False
    with (
        open(answers_path, "a", encoding="utf-8") as handle,
        open(errors_path, "a", encoding="utf-8") as err_handle,
    ):
        for q in remaining:
            if deadline is not None and clk() >= deadline:
                exit_code = 3
                break
            dist_meta = q.get("distractor")
            distractor = chunks_by_id[dist_meta["chunk_id"]] if dist_meta is not None else None
            try:
                state = run_question(graph, q["id"], q["question"], distractor=distractor)
            except (DeadlineReached, MaxCallsReached):
                exit_code = 3
                break
            except LLMCallError as exc:
                err_row = {
                    "qid": q["id"],
                    "status": exc.status,
                    "essais": exc.essais,
                    "classe": exc.classe,
                    "corps": exc.corps,
                }
                err_handle.write(json.dumps(err_row, ensure_ascii=False) + "\n")
                err_handle.flush()
                consecutive_failures += 1
                had_failure = True
                if exc.classe == "fatale" or consecutive_failures >= 3:
                    exit_code = 4
                    break
                continue
            consecutive_failures = 0
            row = {
                "qid": q["id"],
                "reponse": state["reponse"],
                "sources": state["sources"],
                "n_appels": len(state["trace_ids"]),
                "usage": state["usage_total"],
                "trace_ids": state["trace_ids"],
                "contexte_couvre_ancres": _context_covers_anchors(
                    state["chunks"], q.get("needs", [])
                ),
            }
            if dist_meta is not None:
                row["distractor_id"] = dist_meta["chunk_id"]
                row["distracteur_deja_recupere"] = bool(state["distracteur_deja_recupere"])
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
            handle.flush()
            done_qids.add(q["id"])
            save_vector_cache(Path(vector_cache_path), vec_cache)

    if exit_code == 0 and had_failure:
        exit_code = 3

    _write_summary(out_dir, client, len(questions), len(done_qids), politique=politique)
    return exit_code


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Exécution de l'agent LangGraph (M2).")
    parser.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    parser.add_argument("--deadline-seconds", type=float, default=DEFAULT_DEADLINE_SECONDS)
    parser.add_argument("--variant", default=AGENT_VARIANT)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_PATH)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--out", type=Path, default=DEFAULT_AGENT_OUT_DIR)
    parser.add_argument(
        "--politique",
        choices=POLITIQUES_CONTEXTE,
        default=POLITIQUES_CONTEXTE[0],
    )
    parser.add_argument("--fake", action="store_true", help="Utilise FakeEmbedder (local)")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de agent.run.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : analyse les arguments et délègue à run_agent().
    Sortie : code de sortie entier (0, 2, 3 ou 4).
    """
    args = _parse_args(argv)
    return run_agent(
        questions_path=args.questions,
        out_dir=args.out,
        variant=args.variant,
        max_calls=args.max_calls,
        deadline_seconds=args.deadline_seconds,
        limit=args.limit,
        use_fake_embedder=args.fake,
        env=os.environ,
        politique=args.politique,
    )


if __name__ == "__main__":
    sys.exit(main())
