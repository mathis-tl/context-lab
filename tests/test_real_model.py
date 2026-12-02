"""Tests réels sur le modèle gemma via fastembed (exécutés uniquement avec REAL_MODEL_TESTS=1)."""

import json
import math
import os
from pathlib import Path

import pytest

if os.environ.get("REAL_MODEL_TESTS") != "1":
    pytest.skip("REAL_MODEL_TESTS != '1' : tests modèle réel ignorés.", allow_module_level=True)

import fastembed  # noqa: F401
import tokenizers  # noqa: F401

from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    EMBEDDING_DIM,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
    VARIANTS,
)
from rag.corpus import load_pages
from rag.embeddings import FastembedEmbedder, ModelTokenizer
from rag.eval_retrieval import run_evaluation


@pytest.fixture(scope="module")
def real_gemma_env() -> dict:
    """Charge gemma et calcule les vecteurs de tous les chunks et questions."""
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    questions = json.loads(Path(DEFAULT_QUESTIONS_PATH).read_text(encoding="utf-8"))
    emb = FastembedEmbedder(
        model_name=EMBEDDING_MODEL,
        max_tokens=EMBEDDING_MAX_TOKENS,
        query_prefix=EMBEDDING_QUERY_PREFIX,
        doc_prefix=EMBEDDING_DOC_PREFIX,
    )
    tok = ModelTokenizer.from_fastembed(emb)
    chunks_by_variant = {v: make_chunks(pages, v) for v in VARIANTS}
    chunk_vecs = {
        v: emb.embed_documents([c["embed_text"] for c in chunks])
        for v, chunks in chunks_by_variant.items()
    }
    query_vecs = emb.embed_queries([q["question"] for q in questions])
    return {
        "emb": emb,
        "tok": tok,
        "questions": questions,
        "chunks_by_variant": chunks_by_variant,
        "chunk_vecs": chunk_vecs,
        "query_vecs": query_vecs,
    }


def test_gemma_charge(real_gemma_env: dict) -> None:
    """R-G1 : gemma se charge via fastembed sans secret HF et charge son tokenizer."""
    emb = real_gemma_env["emb"]
    tok = real_gemma_env["tok"]
    assert emb.model_name == EMBEDDING_MODEL
    assert tok.path is not None


def test_gemma_dim_768(real_gemma_env: dict) -> None:
    """R-G2 : dimension de sortie == EMBEDDING_DIM (768) pour tous les chunks et questions."""
    for variant, vecs in real_gemma_env["chunk_vecs"].items():
        for i, v in enumerate(vecs):
            assert len(v) == EMBEDDING_DIM, f"{variant} chunk #{i} : dim {len(v)} != {EMBEDDING_DIM}"
    for i, v in enumerate(real_gemma_env["query_vecs"]):
        assert len(v) == EMBEDDING_DIM, f"question #{i} : dim {len(v)} != {EMBEDDING_DIM}"


def test_gemma_max_tokens_2048(real_gemma_env: dict) -> None:
    """R-G3 : préfixe et spéciaux inclus, aucun chunk ni question ne dépasse 2048 tokens."""
    tok = real_gemma_env["tok"]
    total = 0
    for variant, chunks in real_gemma_env["chunks_by_variant"].items():
        for c in chunks:
            total += 1
            n_tok = tok.count_tokens(
                f"{EMBEDDING_DOC_PREFIX}{c['embed_text']}",
                add_special_tokens=True,
            )
            assert n_tok <= EMBEDDING_MAX_TOKENS, (
                f"{variant} {c['id']} : {n_tok} tokens > {EMBEDDING_MAX_TOKENS}"
            )
    assert total == 620
    for i, q in enumerate(real_gemma_env["questions"]):
        n_tok = tok.count_tokens(
            f"{EMBEDDING_QUERY_PREFIX}{q['question']}",
            add_special_tokens=True,
        )
        assert n_tok <= EMBEDDING_MAX_TOKENS, (
            f"question #{i} : {n_tok} tokens > {EMBEDDING_MAX_TOKENS}"
        )


def test_gemma_normalized(real_gemma_env: dict) -> None:
    """R-G4 : tous les vecteurs de chunks et de questions ont une norme dans [0.999, 1.001]."""
    for variant, vecs in real_gemma_env["chunk_vecs"].items():
        for i, v in enumerate(vecs):
            norm = math.sqrt(sum(x * x for x in v))
            assert 0.999 <= norm <= 1.001, f"{variant} chunk #{i} : norme {norm}"
    for i, v in enumerate(real_gemma_env["query_vecs"]):
        norm = math.sqrt(sum(x * x for x in v))
        assert 0.999 <= norm <= 1.001, f"question #{i} : norme {norm}"


def test_gemma_recall_matches_option_c(tmp_path: Path) -> None:
    """R-G5 : embed-eval retrouve les mêmes recall@5 que la mesure Option C (écart <= 0,025)."""
    attendus = {
        "fixed-400": 0.650,
        "fixed-800": 0.675,
        "fixed-1600": 0.875,
        "structure": 0.725,
    }
    rapport = run_evaluation(
        index_dir=tmp_path / "index",
        out_path=tmp_path / "embed-eval.json",
        cache_path=tmp_path / "vectors.json",
        use_fastembed=True,
    )
    for variant, attendu in attendus.items():
        obtenu = rapport["variants"][variant]["all_windows"]["recall"][5]
        assert abs(obtenu - attendu) <= 0.025, (
            f"{variant} : recall@5={obtenu:.3f} vs attendu={attendu:.3f}"
        )
