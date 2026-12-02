"""Évaluation comparative du retrieval (recall@k, bootstrap 95 %, bascule et CLI Actions)."""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from statistics import median

from rag.chunking import make_chunks
from rag.config import (
    BOOTSTRAP_RESAMPLES,
    BOOTSTRAP_SEED,
    DEFAULT_INDEX_DIR,
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    EMBEDDING_CACHE_DIR,
    EMBEDDING_DIM,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
    KS,
    MAX_TEXTS,
    SWITCH_MIN_BEST_RECALL,
    SWITCH_MIN_DIFF,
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
    save_vector_cache,
)
from rag.store import build_index, search
from rag.textnorm import normalize_for_match, strip_strike_marks


def chunk_hits_anchor(chunk_text: str, anchor: str) -> bool:
    """Vérifie si une ancre de question apparaît exactement dans le texte d'un chunk.

    Entrée : chunk_text (str) ; anchor (str, issue de needs[].anchor).
    Comment : retire les marques « ~~ » des deux chaînes via strip_strike_marks, applique
    normalize_for_match, puis teste l'inclusion exacte de l'ancre dans le chunk.
    Exemple : « L’arbitre ~~siffle~~ » contient l'ancre « l'arbitre siffle ».
    Sortie : bool (True si l'ancre est trouvée, False sinon ou si l'ancre est vide).
    """
    ancre_norm = normalize_for_match(strip_strike_marks(anchor))
    if not ancre_norm:
        return False
    chunk_norm = normalize_for_match(strip_strike_marks(chunk_text))
    return ancre_norm in chunk_norm


def bootstrap_ci(
    scores: Sequence[float],
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float, float]:
    """Calcule l'intervalle de confiance bootstrap à 95 % de la moyenne des scores.

    Entrée : scores (Sequence[float], ex. 0.0/1.0 par question) ; n_resamples (int > 0,
    défaut 1000) ; seed (int, défaut 0).
    Comment : tire n_resamples échantillons avec remise de même taille, calcule leur
    moyenne, trie les moyennes et lit les quantiles 2,5 % et 97,5 %.
    Sortie : tuple (borne_basse, borne_haute) ; (0.0, 0.0) si scores est vide.
    """
    if not scores:
        return (0.0, 0.0)
    rng = random.Random(seed)
    n = len(scores)
    moyennes = sorted(
        sum(scores[rng.randrange(n)] for _ in range(n)) / n for _ in range(n_resamples)
    )
    idx_bas = max(0, int(0.025 * (n_resamples - 1)))
    idx_haut = min(n_resamples - 1, int(0.975 * (n_resamples - 1)))
    return (moyennes[idx_bas], moyennes[idx_haut])


def paired_bootstrap_diff(
    scores_a: Sequence[float],
    scores_b: Sequence[float],
    n_resamples: int = BOOTSTRAP_RESAMPLES,
    seed: int = BOOTSTRAP_SEED,
) -> tuple[float, float, float]:
    """Calcule la différence moyenne (A - B) et son intervalle bootstrap 95 % apparié.

    Entrée : scores_a et scores_b (Sequence[float] de même longueur) ; n_resamples ; seed.
    Comment : forme les écarts appariés d_i = a_i - b_i question par question, puis
    applique bootstrap_ci sur ces écarts.
    Sortie : tuple (diff_moyenne, borne_basse, borne_haute).
    Piège : lève ValueError si scores_a et scores_b n'ont pas la même taille.
    """
    if len(scores_a) != len(scores_b):
        raise ValueError("scores_a et scores_b doivent avoir la même longueur.")
    if not scores_a:
        return (0.0, 0.0, 0.0)
    diffs = [a - b for a, b in zip(scores_a, scores_b, strict=True)]
    bas, haut = bootstrap_ci(diffs, n_resamples=n_resamples, seed=seed)
    return (sum(diffs) / len(diffs), bas, haut)


def switch_verdict(
    recall5_by_variant: dict[str, float],
    per_question_hits_5: dict[str, Sequence[float]],
    min_diff: float = SWITCH_MIN_DIFF,
    min_best_recall: float = SWITCH_MIN_BEST_RECALL,
) -> dict:
    """Applique le critère de bascule vers un modèle d'embeddings à plus long contexte.

    Entrée : recall5_by_variant (dict[str, float]) ; per_question_hits_5 (dict des 0/1 par
    question) ; min_diff (défaut 0,10) ; min_best_recall (défaut 0,80).
    Comment : bascule si (a) fixed-1600 dépasse fixed-400 d'au moins min_diff avec borne
    basse bootstrap > 0, OU (b) le meilleur recall@5 est inférieur à min_best_recall.
    Sortie : dict avec « switch » (bool), « reason » (str), « diff_1600_400 », « diff_ci »,
    et « best_recall5 ».
    """
    best = max(recall5_by_variant.values(), default=0.0)
    diff_mean, diff_low, diff_high = 0.0, 0.0, 0.0
    cond_a = False
    if "fixed-1600" in per_question_hits_5 and "fixed-400" in per_question_hits_5:
        diff_mean, diff_low, diff_high = paired_bootstrap_diff(
            per_question_hits_5["fixed-1600"],
            per_question_hits_5["fixed-400"],
        )
        cond_a = diff_mean >= min_diff and diff_low > 0.0
    cond_b = best < min_best_recall

    raisons: list[str] = []
    if cond_a:
        raisons.append(
            f"fixed-1600 bat fixed-400 de {diff_mean:.3f} (IC95 [{diff_low:.3f}, {diff_high:.3f}])"
        )
    if cond_b:
        raisons.append(f"meilleur recall@5 ({best:.3f}) < {min_best_recall:.2f}")
    return {
        "switch": cond_a or cond_b,
        "reason": "; ".join(raisons) if raisons else "critère non déclenché",
        "diff_1600_400": diff_mean,
        "diff_ci": [diff_low, diff_high],
        "best_recall5": best,
    }


def agent_tokens_estimate(
    chunks: Sequence[dict],
    ks: Sequence[int] = KS,
    tokenize: Callable[[str], list[str]] | None = None,
) -> dict[int, int]:
    """Estime le nombre de tokens fournis à l'agent (k × médiane des tokens par chunk).

    Entrée : chunks (Sequence[dict] avec clé « text ») ; ks (Sequence[int]) ; tokenize
    (callable optionnel, défaut découpage par espaces).
    Comment : calcule la médiane du nombre de tokens sur chunk["text"] puis multiplie par k.
    Sortie : dict[int, int] associant chaque k à l'estimation de tokens donnés à l'agent.
    """
    if not chunks:
        return {k: 0 for k in ks}
    tok_fn = tokenize or (lambda s: s.split())
    med = median(len(tok_fn(c["text"])) for c in chunks)
    return {k: round(k * med) for k in ks}


def _question_hit(retrieved_chunks: Sequence[dict], question: dict) -> float:
    needs = question.get("needs", [])
    if not needs:
        return 0.0
    return (
        1.0
        if all(any(chunk_hits_anchor(c["text"], need["anchor"]) for c in retrieved_chunks) for need in needs)
        else 0.0
    )


def recall_at_k(
    db_path: Path,
    questions: Sequence[dict],
    query_vectors: Sequence[list[float]],
    ks: Sequence[int] = KS,
    first_window_only: bool = False,
) -> dict:
    """Calcule le recall@k global, par type (single/multi) et l'IC95 sur recall@5.

    Entrée : db_path (Path) de l'index sqlite-vec ; questions ; query_vectors (alignés sur
    questions) ; ks (défaut (1, 3, 5, 10)) ; first_window_only (False = toutes fenêtres).
    Comment : interroge search(..., k=max(ks)) une fois par question puis mesure si toutes
    les ancres de la question figurent dans les k premiers chunks.
    Sortie : dict avec « recall » ({k: float}), « by_type » (single/multi), « hits_at_5 »,
    et « recall5_ci95 ».
    """
    max_k = max(ks)
    hits_by_k: dict[int, list[float]] = {k: [] for k in ks}
    hits_by_type: dict[str, dict[int, list[float]]] = {
        "single": {k: [] for k in ks},
        "multi": {k: [] for k in ks},
    }

    for q, qvec in zip(questions, query_vectors, strict=True):
        top = search(db_path, qvec, k=max_k, first_window_only=first_window_only)
        qtype = q.get("type", "single")
        for k in ks:
            h = _question_hit(top[:k], q)
            hits_by_k[k].append(h)
            if qtype in hits_by_type:
                hits_by_type[qtype][k].append(h)

    def _mean(vals: Sequence[float]) -> float:
        return sum(vals) / len(vals) if vals else 0.0

    recall = {k: _mean(hits_by_k[k]) for k in ks}
    by_type = {
        t: {k: _mean(hits_by_type[t][k]) for k in ks}
        for t in ("single", "multi")
    }
    hits_5 = hits_by_k.get(5, [])
    ci_5 = list(bootstrap_ci(hits_5)) if hits_5 else [0.0, 0.0]
    return {
        "recall": recall,
        "by_type": by_type,
        "hits_at_5": hits_5,
        "recall5_ci95": ci_5,
    }


def evaluate_variant(
    variant: str,
    chunks: list[dict],
    questions: Sequence[dict],
    embedder: FakeEmbedder | FastembedEmbedder,
    db_path: Path,
    ks: Sequence[int] = KS,
    cache: dict[str, list[float]] | None = None,
    tokenize: Callable[[str], list[str]] | None = None,
    on_batch: Callable[[dict[str, list[float]]], None] | None = None,
    deadline: float | None = None,
    clock: Callable[[], float] | None = None,
) -> dict:
    """Indexe une variante (chunk entier, 1 vecteur par chunk) et évalue recall@k.

    Entrée : variant (str) ; chunks ; questions ; embedder ; db_path ; ks ;
    cache optionnel ; tokenize optionnel ; on_batch, deadline et clock optionnels.
    Comment : 1) vectorise chaque chunk["embed_text"] entier via embed_documents et les
    questions via embed_queries (avec cache par empreinte incluant modèle et préfixe) ;
    2) insère exactement une ligne de fenêtre de rang 0 par chunk dans sqlite-vec ;
    3) évalue recall_at_k (le score d'un chunk est la similarité de ce seul vecteur).
    Sortie : dict contenant all_windows, first_window, stats d'embeddings et tokens agent.
    """
    max_tokens = getattr(embedder, "max_tokens", EMBEDDING_MAX_TOKENS)
    doc_prefix = getattr(embedder, "doc_prefix", "")
    query_prefix = getattr(embedder, "query_prefix", "")

    w_vecs, w_stats = embed_in_batches(
        [c["embed_text"] for c in chunks],
        embedder,
        cache=cache,
        window_tokens=max_tokens,
        overlap=0,
        prefix=doc_prefix,
        embed_fn=embedder.embed_documents,
        on_batch=on_batch,
        deadline=deadline,
        clock=clock,
    )
    q_vecs, q_stats = embed_in_batches(
        [q["question"] for q in questions],
        embedder,
        cache=cache,
        window_tokens=max_tokens,
        overlap=0,
        prefix=query_prefix,
        embed_fn=embedder.embed_queries,
        on_batch=on_batch,
        deadline=deadline,
        clock=clock,
    )

    dim = len(w_vecs[0]) if w_vecs else getattr(embedder, "dim", EMBEDDING_DIM)
    window_vectors = [
        (c["id"], 0, vec)
        for c, vec in zip(chunks, w_vecs, strict=True)
    ]
    build_index(db_path, chunks, window_vectors, dim=dim)

    all_w = recall_at_k(db_path, questions, q_vecs, ks=ks, first_window_only=False)
    first_w = recall_at_k(db_path, questions, q_vecs, ks=ks, first_window_only=True)
    return {
        "variant": variant,
        "n_chunks": len(chunks),
        "n_windows": len(chunks),
        "embed_stats": {
            "computed": w_stats["computed"] + q_stats["computed"],
            "cached": w_stats["cached"] + q_stats["cached"],
        },
        "agent_tokens": agent_tokens_estimate(chunks, ks=ks, tokenize=tokenize),
        "all_windows": all_w,
        "first_window": first_w,
    }


def run_evaluation(
    pages_path: Path = DEFAULT_PAGES_PATH,
    questions_path: Path = DEFAULT_QUESTIONS_PATH,
    index_dir: Path = DEFAULT_INDEX_DIR,
    out_path: Path = Path("results/embed-eval.json"),
    cache_path: Path = Path(EMBEDDING_CACHE_DIR) / "vectors.json",
    use_fastembed: bool = False,
    max_texts: int = MAX_TEXTS,
    deadline_seconds: float | None = 780.0,
) -> dict:
    """Exécute le banc d'essai retrieval complet sur les 4 variantes et écrit le JSON.

    Entrée : pages_path, questions_path, index_dir, out_path, cache_path, use_fastembed
    (False = FakeEmbedder local, True = FastembedEmbedder dans Actions), max_texts (3000),
    deadline_seconds (float optionnel, défaut 780 s = 13 min).
    Comment : 1) prépare les chunks et fenêtres des 4 variantes et affiche le budget
    avant calcul (calls: 0, estimated_tokens: 0, textes par variante) ; 2) refuse si le
    total dépasse max_texts ; 3) calcule ou lit en cache les vecteurs en sauvegardant
    après chaque lot ; 4) évalue les deux modes et calcule le verdict du critère de bascule.
    Sortie : dict complet des résultats écrit aussi dans out_path.
    Piège : lève ValueError si le nombre total de textes dépasse max_texts ; lève
    DeadlineReached après sauvegarde finale du cache si deadline_seconds est dépassé.
    """
    t0 = time.monotonic()
    deadline = (t0 + deadline_seconds) if deadline_seconds is not None else None
    pages = load_pages(pages_path)
    questions = json.loads(questions_path.read_text(encoding="utf-8"))

    embedder: FakeEmbedder | FastembedEmbedder
    tok_fn: Callable[[str], list[str]] | None = None
    if use_fastembed:
        embedder = FastembedEmbedder(
            model_name=EMBEDDING_MODEL,
            max_tokens=EMBEDDING_MAX_TOKENS,
            query_prefix=EMBEDDING_QUERY_PREFIX,
            doc_prefix=EMBEDDING_DOC_PREFIX,
        )
        tokenizer = ModelTokenizer.from_fastembed(embedder)
        tok_fn = tokenizer.tokenize
    else:
        embedder = FakeEmbedder()

    chunks_par_variante = {v: make_chunks(pages, v) for v in VARIANTS}
    fenetres_par_variante = {v: len(cs) for v, cs in chunks_par_variante.items()}
    total_textes = sum(fenetres_par_variante.values()) + len(questions)

    print("Budget prévu (embeddings locaux sans API) :")
    print(f"  calls: 0, estimated_tokens: 0, max_texts: {max_texts}")
    for v, n_w in fenetres_par_variante.items():
        print(f"  {v}: {len(chunks_par_variante[v])} chunks, {n_w} vecteurs")
    print(f"  questions: {len(questions)} | total textes: {total_textes}")

    if total_textes > max_texts:
        raise ValueError(f"Budget dépassé : {total_textes} textes > plafond {max_texts}.")

    vec_cache = load_vector_cache(cache_path)

    resultats_variantes: dict[str, dict] = {}
    durees: dict[str, float] = {}
    try:
        for v in VARIANTS:
            tv0 = time.monotonic()
            resultats_variantes[v] = evaluate_variant(
                variant=v,
                chunks=chunks_par_variante[v],
                questions=questions,
                embedder=embedder,
                db_path=index_dir / f"{v}.sqlite",
                cache=vec_cache,
                tokenize=tok_fn,
                on_batch=lambda c: save_vector_cache(cache_path, c),
                deadline=deadline,
                clock=time.monotonic,
            )
            durees[v] = round(time.monotonic() - tv0, 2)
    except DeadlineReached:
        save_vector_cache(cache_path, vec_cache)
        raise

    save_vector_cache(cache_path, vec_cache)

    recall5_all = {v: resultats_variantes[v]["all_windows"]["recall"][5] for v in VARIANTS}
    hits5_all = {v: resultats_variantes[v]["all_windows"]["hits_at_5"] for v in VARIANTS}
    verdict = switch_verdict(recall5_all, hits5_all)

    rapport = {
        "model": getattr(embedder, "model_name", EMBEDDING_MODEL),
        "window_unit": "tokens" if use_fastembed else "mots",
        "budget": {
            "calls": 0,
            "estimated_tokens": 0,
            "total_texts": total_textes,
            "windows_by_variant": fenetres_par_variante,
        },
        "variants": resultats_variantes,
        "verdict": verdict,
        "durations_s": {**durees, "total": round(time.monotonic() - t0, 2)},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(rapport, ensure_ascii=False, indent=2), encoding="utf-8")
    return rapport


def main() -> None:
    """Point d'entrée CLI pour lancer l'évaluation retrieval (local ou Actions).

    Entrée : arguments CLI (--fastembed, --max-texts, --out, --index-dir, --cache,
    --deadline-seconds).
    Comment : analyse les options avec argparse puis exécute run_evaluation ; sort avec
    le code 3 si l'échéance est dépassée (cache sauvegardé pour reprise).
    Sortie : None (écrit le JSON de résultats et affiche un résumé).
    """
    parser = argparse.ArgumentParser(description="Évaluation retrieval M1b2")
    parser.add_argument("--fastembed", action="store_true", help="Utiliser fastembed (Actions)")
    parser.add_argument("--max-texts", type=int, default=MAX_TEXTS)
    parser.add_argument("--out", type=Path, default=Path("results/embed-eval.json"))
    parser.add_argument("--index-dir", type=Path, default=DEFAULT_INDEX_DIR)
    parser.add_argument("--cache", type=Path, default=Path(EMBEDDING_CACHE_DIR) / "vectors.json")
    parser.add_argument("--deadline-seconds", type=float, default=780.0)
    args = parser.parse_args()

    try:
        rapport = run_evaluation(
            index_dir=args.index_dir,
            out_path=args.out,
            cache_path=args.cache,
            use_fastembed=args.fastembed,
            max_texts=args.max_texts,
            deadline_seconds=args.deadline_seconds,
        )
    except DeadlineReached as err:
        print(
            f"Arrêt propre avant coupure (incomplet, relancer) : {err}",
            file=sys.stderr,
        )
        sys.exit(3)
    print(f"Verdict bascule : {rapport['verdict']}")


if __name__ == "__main__":
    main()
