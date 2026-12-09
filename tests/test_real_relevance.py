"""Test réel de reproduction des contextes M3 via FastembedEmbedder (Actions uniquement)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

if os.environ.get("REAL_MODEL_TESTS") != "1":
    pytest.skip("REAL_MODEL_TESTS != '1' : test modèle réel ignoré.", allow_module_level=True)

import fastembed  # noqa: F401
import tokenizers  # noqa: F401

from agent.config import SEUIL_PERT_EVALUER
from agent.graph import filtre_pertinence, scores_question
from lab.ablation import (
    DEFAULT_CONTEXTS_PATH,
    DEFAULT_EVALUER_CONTEXTS_PATH,
    DEFAULT_IMPORTANCE_PATH,
    DEFAULT_QUESTIONS_M3_PATH,
    DEFAULT_RELEVANCE_PATH,
    build_evaluer_variants,
    rebuild_segments,
)
from lab.relevance_probe import compute_relevance_scores
from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
)
from rag.corpus import load_pages
from rag.embeddings import FastembedEmbedder


def test_relevance_reproduces_m3_order() -> None:
    """Vérifie que FastembedEmbedder reproduit l'ordre exact des 30 contextes M3 figés."""
    contexts = json.loads(Path(DEFAULT_CONTEXTS_PATH).read_text(encoding="utf-8"))
    questions = json.loads(Path(DEFAULT_QUESTIONS_M3_PATH).read_text(encoding="utf-8"))
    importance = json.loads(Path(DEFAULT_IMPORTANCE_PATH).read_text(encoding="utf-8"))
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    embedder = FastembedEmbedder(
        model_name=EMBEDDING_MODEL,
        max_tokens=EMBEDDING_MAX_TOKENS,
        query_prefix=EMBEDDING_QUERY_PREFIX,
        doc_prefix=EMBEDDING_DOC_PREFIX,
    )
    result = compute_relevance_scores(contexts, questions, importance, chunks_by_id, embedder)
    assert result["nb_reproduits"] == 30


def test_agent_scores_match_relevance() -> None:
    """Vérifie que scores_question et filtre_pertinence de l'agent reproduisent M5b1/M5c2."""
    questions = json.loads(Path(DEFAULT_QUESTIONS_M3_PATH).read_text(encoding="utf-8"))
    questions_by_id = {str(q["id"]): q for q in questions}
    importance = json.loads(Path(DEFAULT_IMPORTANCE_PATH).read_text(encoding="utf-8"))
    relevance = json.loads(Path(DEFAULT_RELEVANCE_PATH).read_text(encoding="utf-8"))
    ev_contexts = json.loads(Path(DEFAULT_EVALUER_CONTEXTS_PATH).read_text(encoding="utf-8"))
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, str(ev_contexts["variant"]))}

    embedder = FastembedEmbedder(
        model_name=EMBEDDING_MODEL,
        max_tokens=EMBEDDING_MAX_TOKENS,
        query_prefix=EMBEDDING_QUERY_PREFIX,
        doc_prefix=EMBEDDING_DOC_PREFIX,
    )
    vector_cache: dict[str, list[float]] = {}

    assert len(questions) == 30
    for q in questions:
        qid = str(q["id"])
        rel_q = relevance["questions"][qid]
        q_chunks = [chunks_by_id[str(item["chunk_id"])] for item in rel_q["chunks"]]
        computed = scores_question(str(q["question"]), q_chunks, embedder, vector_cache)
        for item in rel_q["chunks"]:
            cid = str(item["chunk_id"])
            assert abs(computed[cid] - float(item["score_question"])) <= 1e-6

    rang1 = [(k, v) for k, v in ev_contexts["questions"].items() if v["rang_evaluer"] == 1]
    assert len(rang1) == 30
    for key, ctx in rang1:
        qid = str(ctx["qid"])
        segs = rebuild_segments(ctx, chunks_by_id)
        chunk_ids = [str(s["source"]) for s in segs if s["type"] == "chunk"]
        ctx_chunks = [chunks_by_id[cid] for cid in chunk_ids]
        computed = scores_question(
            str(questions_by_id[qid]["question"]), ctx_chunks, embedder, vector_cache
        )
        imp_q = importance["questions"][qid]
        distractors = [str(c["chunk_id"]) for c in imp_q["chunks"] if c["distracteur"]]
        distractor_id = distractors[0] if distractors else None
        kept = filtre_pertinence(chunk_ids, computed, distractor_id, SEUIL_PERT_EVALUER)

        variants = build_evaluer_variants(key, segs, imp_q, relevance["questions"][qid])
        pert08 = next(v for v in variants if v["variante"] == "ev-pert08-rep-1")
        retired_seg_ids = set(pert08["retires"])
        expected_kept = [
            str(s["source"])
            for s in segs
            if s["type"] == "chunk" and str(s["id"]) not in retired_seg_ids
        ]
        assert kept == expected_kept, f"Écart pour {key} ({qid})"
