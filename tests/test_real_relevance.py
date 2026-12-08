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

from lab.ablation import (
    DEFAULT_CONTEXTS_PATH,
    DEFAULT_IMPORTANCE_PATH,
    DEFAULT_QUESTIONS_M3_PATH,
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
