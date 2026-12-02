"""Évaluation comparative Option C (modèles à contexte long sans fenêtres, TF-IDF et mélange)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path

from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    EMBEDDING_CACHE_DIR,
    KS,
    MAX_TEXTS,
    OPTION_C_MODELS,
    VARIANTS,
)
from rag.corpus import load_pages
from rag.embeddings import (
    DeadlineReached,
    FakeEmbedder,
    FastembedEmbedder,
    ModelTokenizer,
    embed_in_batches,
    load_vector_cache,
    make_fingerprint,
    save_vector_cache,
)
from rag.eval_retrieval import (
    _question_hit,
    agent_tokens_estimate,
    bootstrap_ci,
    chunk_hits_anchor,
)
from rag.lexical import mix_scores, tfidf_scores


def _score_ranking(
    chunks: Sequence[dict],
    questions: Sequence[dict],
    score_matrix: Sequence[Sequence[float]],
    ks: Sequence[int] = KS,
) -> dict:
    """Calcule recall@k, by_type, hits_at_5, passage_recall_at_5 et IC95 pour un classement."""
    max_k = max(ks)
    hits_by_k: dict[int, list[float]] = {k: [] for k in ks}
    hits_by_type: dict[str, dict[int, list[float]]] = {
        "single": {k: [] for k in ks},
        "multi": {k: [] for k in ks},
    }
    ancres_total = 0
    ancres_trouvees_5 = 0

    for q, row in zip(questions, score_matrix, strict=True):
        top_idx = sorted(range(len(chunks)), key=lambda i: row[i], reverse=True)[:max_k]
        top_chunks = [chunks[i] for i in top_idx]
        qtype = q.get("type", "single")
        for k in ks:
            h = _question_hit(top_chunks[:k], q)
            hits_by_k[k].append(h)
            if qtype in hits_by_type:
                hits_by_type[qtype][k].append(h)

        top5 = top_chunks[:5]
        for need in q.get("needs", []):
            ancres_total += 1
            if any(chunk_hits_anchor(c["text"], need["anchor"]) for c in top5):
                ancres_trouvees_5 += 1

    def _mean(vals: Sequence[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    recall = {k: _mean(hits_by_k[k]) for k in ks}
    by_type = {t: {k: _mean(hits_by_type[t][k]) for k in ks} for t in ("single", "multi")}
    hits_5 = hits_by_k.get(5, [])
    ci_5 = list(bootstrap_ci(hits_5)) if hits_5 else [0.0, 0.0]
    passage_recall_5 = ancres_trouvees_5 / ancres_total if ancres_total else 0.0
    return {
        "recall": recall,
        "by_type": by_type,
        "hits_at_5": hits_5,
        "passage_recall_at_5": passage_recall_5,
        "recall5_ci95": ci_5,
    }


def _dot_matrix(
    q_vecs: Sequence[Sequence[float]],
    c_vecs: Sequence[Sequence[float]],
) -> list[list[float]]:
    """Calcule la matrice des produits scalaires questions × chunks."""
    return [
        [sum(a * b for a, b in zip(qv, cv, strict=True)) for cv in c_vecs]
        for qv in q_vecs
    ]


def _check_duration_guard(
    texts_by_variant: dict[str, Sequence[str]],
    q_texts: Sequence[str],
    embedder: FakeEmbedder | FastembedEmbedder,
    vec_cache: dict[str, list[float]],
    max_tokens: int,
    doc_prefix: str,
    query_prefix: str,
    probe_batch: int,
    max_seconds: float,
    clock: Callable[[], float],
    on_batch: Callable[[dict[str, list[float]]], None] | None = None,
    deadline: float | None = None,
) -> float:
    """Mesure un échantillon réparti (8 par variante) et projette la durée par caractères."""
    model_name = getattr(embedder, "model_name", "unknown")
    version = getattr(embedder, "version", "unknown")

    all_uncached_chars = 0
    seen_all: set[str] = set()
    for ts in texts_by_variant.values():
        for txt in ts:
            fp = make_fingerprint(model_name, version, max_tokens, 0, txt, prefix=doc_prefix)
            if fp not in vec_cache and fp not in seen_all:
                seen_all.add(fp)
                all_uncached_chars += len(f"{doc_prefix}{txt}")
    for q in q_texts:
        fp = make_fingerprint(model_name, version, max_tokens, 0, q, prefix=query_prefix)
        if fp not in vec_cache and fp not in seen_all:
            seen_all.add(fp)
            all_uncached_chars += len(f"{query_prefix}{q}")

    per_variant = max(1, probe_batch // max(1, len(texts_by_variant)))
    uncached: list[str] = []
    seen_probe: set[str] = set()
    for ts in texts_by_variant.values():
        taken = 0
        for txt in ts:
            fp = make_fingerprint(model_name, version, max_tokens, 0, txt, prefix=doc_prefix)
            if fp not in vec_cache and fp not in seen_probe:
                seen_probe.add(fp)
                uncached.append(txt)
                taken += 1
                if taken >= per_variant or len(uncached) >= probe_batch:
                    break
        if len(uncached) >= probe_batch:
            break

    if not uncached:
        return 0.0

    t0 = clock()
    _, stats = embed_in_batches(
        uncached,
        embedder,
        batch_size=probe_batch,
        cache=vec_cache,
        window_tokens=max_tokens,
        overlap=0,
        prefix=doc_prefix,
        embed_fn=embedder.embed_documents,
        on_batch=on_batch,
        deadline=deadline,
        clock=clock,
    )
    elapsed = clock() - t0
    sampled_chars = sum(len(f"{doc_prefix}{t}") for t in uncached)
    remaining_chars = max(0, all_uncached_chars - sampled_chars)
    if stats["computed"] > 0 and sampled_chars > 0:
        projected = elapsed + (elapsed / sampled_chars) * remaining_chars
        if projected > max_seconds:
            raise RuntimeError(
                f"Garde-fou durée dépassé : {projected:.1f}s projetées "
                f"({elapsed:.2f}s pour {sampled_chars} car., {remaining_chars} car. restants) "
                f"> {max_seconds:.1f}s."
            )
    return elapsed


def run_option_c(
    model_key: str,
    pages_path: Path = DEFAULT_PAGES_PATH,
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    cache_path: Path = Path(EMBEDDING_CACHE_DIR) / "option-c-vectors.json",
    out_path: Path | None = None,
    max_seconds: float = 600.0,
    probe_batch: int = 32,
    max_texts: int = MAX_TEXTS,
    embedder: FakeEmbedder | FastembedEmbedder | None = None,
    clock: Callable[[], float] | None = None,
    deadline_seconds: float | None = 780.0,
) -> dict:
    """Exécute l'évaluation Option C sur les 4 variantes sans fenêtres et écrit le JSON.

    Entrée : model_key (« gemma » ou « e5 ») ; chemins corpus/questions/cache/sortie ;
    max_seconds (défaut 600) ; probe_batch (défaut 32) ; max_texts (défaut MAX_TEXTS) ;
    embedder optionnel (injecté pour les tests) ; clock (horloge injectable) ;
    deadline_seconds (float optionnel, défaut 780 s = 13 min).
    Comment : 1) vérifie le plafond max_texts ; 2) charge le modèle avec ses préfixes ;
    3) mesure un échantillon réparti (8 par variante) et projette par caractères ;
    4) vectorise chunks et questions avec sauvegarde après chaque lot et arrêt sur
    DeadlineReached ; 5) calcule les 3 classements (modèle, TF-IDF, mélange 0,5).
    Sortie : dict complet écrit aussi dans out_path.
    Piège : lève ValueError si model_key inconnu ou budget dépassé ; RuntimeError si le
    garde-fou de durée est dépassé ; DeadlineReached après sauvegarde si échéance atteinte.
    """
    if model_key not in OPTION_C_MODELS:
        raise ValueError(
            f"Modèle Option C inconnu : {model_key!r}. Attendus : {tuple(OPTION_C_MODELS)}."
        )
    if probe_batch <= 0:
        raise ValueError("probe_batch doit être strictement positif.")

    clk = clock if clock is not None else time.monotonic
    t_total0 = clk()
    deadline = (t_total0 + deadline_seconds) if deadline_seconds is not None else None
    cfg = OPTION_C_MODELS[model_key]
    pages = load_pages(pages_path)
    questions = json.loads(questions_path.read_text(encoding="utf-8"))
    chunks_by_variant = {v: make_chunks(pages, v) for v in VARIANTS}
    chunks_count = {v: len(cs) for v, cs in chunks_by_variant.items()}
    total_texts = sum(chunks_count.values()) + len(questions)

    print("Budget prévu (Option C sans API) :")
    print(f"  model: {cfg['model']}, calls: 0, estimated_tokens: 0, max_texts: {max_texts}")
    for v, n_c in chunks_count.items():
        print(f"  {v}: {n_c} chunks")
    print(f"  questions: {len(questions)} | total textes: {total_texts}")

    if total_texts > max_texts:
        raise ValueError(f"Budget dépassé : {total_texts} textes > plafond {max_texts}.")

    t_load0 = clk()
    tok_fn: Callable[[str], list[str]] | None = None
    if embedder is None:
        emb: FakeEmbedder | FastembedEmbedder = FastembedEmbedder(
            model_name=cfg["model"],
            max_tokens=cfg["max_tokens"],
            query_prefix=cfg["query_prefix"],
            doc_prefix=cfg["doc_prefix"],
        )
        tok_fn = ModelTokenizer.from_fastembed(emb).tokenize
    else:
        emb = embedder
    dur_load = clk() - t_load0

    vec_cache = load_vector_cache(cache_path)
    texts_by_variant = {v: [c["embed_text"] for c in chunks_by_variant[v]] for v in VARIANTS}
    q_texts = [q["question"] for q in questions]
    def _on_batch_save(c: dict[str, list[float]]) -> None:
        save_vector_cache(cache_path, c)

    on_batch_save = _on_batch_save

    try:
        dur_probe = _check_duration_guard(
            texts_by_variant=texts_by_variant,
            q_texts=q_texts,
            embedder=emb,
            vec_cache=vec_cache,
            max_tokens=cfg["max_tokens"],
            doc_prefix=cfg["doc_prefix"],
            query_prefix=cfg["query_prefix"],
            probe_batch=probe_batch,
            max_seconds=max_seconds,
            clock=clk,
            on_batch=on_batch_save,
            deadline=deadline,
        )

        t_q0 = clk()
        q_vecs, q_stats = embed_in_batches(
            q_texts,
            emb,
            cache=vec_cache,
            window_tokens=cfg["max_tokens"],
            overlap=0,
            prefix=cfg["query_prefix"],
            embed_fn=emb.embed_queries,
            on_batch=on_batch_save,
            deadline=deadline,
            clock=clk,
        )
        dur_queries = clk() - t_q0

        t_docs0 = clk()
        variants_out: dict[str, dict] = {}
        tokens_agent_out: dict[str, dict[int, int]] = {}
        for v in VARIANTS:
            chunks = chunks_by_variant[v]
            c_texts = texts_by_variant[v]
            c_vecs, c_stats = embed_in_batches(
                c_texts,
                emb,
                cache=vec_cache,
                window_tokens=cfg["max_tokens"],
                overlap=0,
                prefix=cfg["doc_prefix"],
                embed_fn=emb.embed_documents,
                on_batch=on_batch_save,
                deadline=deadline,
                clock=clk,
            )
            m_scores = _dot_matrix(q_vecs, c_vecs)
            l_scores = tfidf_scores(q_texts, c_texts)
            x_scores = mix_scores(m_scores, l_scores, alpha=0.5)

            tok_est = agent_tokens_estimate(chunks, ks=KS, tokenize=tok_fn)
            tokens_agent_out[v] = tok_est
            variants_out[v] = {
                "n_chunks": len(chunks),
                "embed_stats": {
                    "computed": c_stats["computed"] + q_stats["computed"],
                    "cached": c_stats["cached"] + q_stats["cached"],
                },
                "tokens_agent": tok_est,
                "rankings": {
                    "model": _score_ranking(chunks, questions, m_scores, ks=KS),
                    "lexical": _score_ranking(chunks, questions, l_scores, ks=KS),
                    "mix": _score_ranking(chunks, questions, x_scores, ks=KS),
                },
            }
        dur_docs = dur_probe + (clk() - t_docs0)
    except DeadlineReached:
        save_vector_cache(cache_path, vec_cache)
        raise

    save_vector_cache(cache_path, vec_cache)

    cible = out_path if out_path is not None else Path(f"results/option-c-{model_key}.json")
    rapport = {
        "model": cfg["model"],
        "model_key": model_key,
        "fastembed_version": getattr(emb, "version", "unknown"),
        "window_unit": "chunk entier",
        "budget": {
            "calls": 0,
            "estimated_tokens": 0,
            "total_texts": total_texts,
            "chunks_by_variant": chunks_count,
        },
        "durations_s": {
            "load_model": round(dur_load, 2),
            "embed_documents": round(dur_docs, 2),
            "embed_queries": round(dur_queries, 2),
            "total": round(clk() - t_total0, 2),
        },
        "tokens_agent": tokens_agent_out,
        "variants": variants_out,
    }
    cible.parent.mkdir(parents=True, exist_ok=True)
    cible.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return rapport


def main() -> None:
    """Point d'entrée CLI pour l'évaluation Option C.

    Entrée : arguments CLI (--model, --cache, --out, --max-seconds, --probe-batch,
    --max-texts).
    Comment : analyse les options avec argparse, exécute run_option_c et quitte avec
    le code 1 en cas de dépassement du budget ou du garde-fou de durée.
    Sortie : None (écrit le JSON de résultats).
    """
    parser = argparse.ArgumentParser(description="Évaluation Option C (modèles à contexte long)")
    parser.add_argument("--model", required=True, choices=tuple(OPTION_C_MODELS))
    parser.add_argument(
        "--cache",
        type=Path,
        default=Path(EMBEDDING_CACHE_DIR) / "option-c-vectors.json",
    )
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--max-seconds", type=float, default=600.0)
    parser.add_argument("--probe-batch", type=int, default=32)
    parser.add_argument("--max-texts", type=int, default=MAX_TEXTS)
    parser.add_argument("--deadline-seconds", type=float, default=780.0)
    args = parser.parse_args()

    try:
        run_option_c(
            model_key=args.model,
            cache_path=args.cache,
            out_path=args.out,
            max_seconds=args.max_seconds,
            probe_batch=args.probe_batch,
            max_texts=args.max_texts,
            deadline_seconds=args.deadline_seconds,
        )
    except DeadlineReached as err:
        print(
            f"Arrêt propre avant coupure (incomplet, relancer) : {err}",
            file=sys.stderr,
        )
        sys.exit(3)
    except (ValueError, RuntimeError) as err:
        print(f"Erreur Option C : {err}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
