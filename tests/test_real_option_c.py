"""Tests réels Option C dans Actions (exécutés uniquement avec REAL_MODEL_TESTS=1)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

if os.environ.get("REAL_MODEL_TESTS") != "1":
    pytest.skip("REAL_MODEL_TESTS != '1' : tests Option C ignorés.", allow_module_level=True)

import fastembed  # noqa: F401
import tokenizers  # noqa: F401

from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    OPTION_C_MODELS,
    VARIANTS,
)
from rag.corpus import load_pages
from rag.embeddings import FastembedEmbedder, ModelTokenizer, normalize


def _cosine(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True))


@pytest.fixture(scope="module")
def option_c_env() -> dict:
    model_key = os.environ.get("OPTION_C_MODEL", "")
    if model_key not in OPTION_C_MODELS:
        pytest.fail(
            f"OPTION_C_MODEL obligatoire parmi {tuple(OPTION_C_MODELS)}, reçu : {model_key!r}."
        )
    cfg = OPTION_C_MODELS[model_key]
    emb = FastembedEmbedder(
        model_name=cfg["model"],
        max_tokens=cfg["max_tokens"],
        query_prefix=cfg["query_prefix"],
        doc_prefix=cfg["doc_prefix"],
    )
    tok = ModelTokenizer.from_fastembed(emb)
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    questions = json.loads(Path(DEFAULT_QUESTIONS_PATH).read_text(encoding="utf-8"))
    chunks_by_variant = {v: make_chunks(pages, v) for v in VARIANTS}
    return {
        "key": model_key,
        "cfg": cfg,
        "emb": emb,
        "tok": tok,
        "questions": questions,
        "chunks_by_variant": chunks_by_variant,
    }


def test_real_c1_model_loads_and_dim(option_c_env: dict) -> None:
    """R-C1 : le modèle se charge et la dimension du vecteur correspond à OPTION_C_MODELS."""
    emb = option_c_env["emb"]
    cfg = option_c_env["cfg"]
    vecs = emb.embed_queries(["test dimension"])
    assert len(vecs) == 1
    assert len(vecs[0]) == cfg["dim"]


def test_real_c2_tokenizer_path_matches_model(option_c_env: dict) -> None:
    """R-C2 : le tokenizer chargé par from_fastembed correspond au modèle demandé."""
    tok = option_c_env["tok"]
    short_name = option_c_env["cfg"]["model"].split("/")[-1].lower()
    assert tok.path is not None, "ModelTokenizer.path est None (tokenizer interne utilisé)."
    assert short_name in str(tok.path).lower(), (
        f"Chemin tokenizer {tok.path} ne contient pas {short_name!r}."
    )


def test_real_c3_all_620_chunks_within_max_tokens(option_c_env: dict) -> None:
    """R-C3 : les 620 chunks des 4 variantes tiennent dans max_tokens avec préfixe et spéciaux."""
    tok = option_c_env["tok"]
    cfg = option_c_env["cfg"]
    prefix = cfg["doc_prefix"]
    max_tok = cfg["max_tokens"]
    total = 0
    for variant, chunks in option_c_env["chunks_by_variant"].items():
        for chunk in chunks:
            total += 1
            n_tok = tok.count_tokens(f"{prefix}{chunk['embed_text']}", add_special_tokens=True)
            assert n_tok <= max_tok, (
                f"{variant} {chunk['id']} : {n_tok} tokens > {max_tok} (préfixe inclus)."
            )
    assert total == 620


def test_real_c4_prefixes_applied_and_effective(option_c_env: dict) -> None:
    """R-C4 : wrapper == fastembed(préfixé) et vecteur préfixé != non préfixé (40Q + 59 chunks)."""
    emb = option_c_env["emb"]
    cfg = option_c_env["cfg"]
    q_texts = [q["question"] for q in option_c_env["questions"]]
    c_texts = [c["embed_text"] for c in option_c_env["chunks_by_variant"]["fixed-1600"]]
    assert len(q_texts) == 40
    assert len(c_texts) == 59

    q_wrap = emb.embed_queries(q_texts)
    q_manual = [
        normalize(v.tolist())
        for v in emb._model.embed([f"{cfg['query_prefix']}{t}" for t in q_texts])
    ]
    q_raw = [normalize(v.tolist()) for v in emb._model.embed(q_texts)]

    for i, (vw, vm, vr) in enumerate(zip(q_wrap, q_manual, q_raw, strict=True)):
        assert _cosine(vw, vm) >= 0.9999, f"Question {i} : wrapper != manuel"
        assert _cosine(vw, vr) < 0.9999, f"Question {i} : préfixe sans effet"

    c_wrap = emb.embed_documents(c_texts)
    c_manual = [
        normalize(v.tolist())
        for v in emb._model.embed([f"{cfg['doc_prefix']}{t}" for t in c_texts])
    ]
    c_raw = [normalize(v.tolist()) for v in emb._model.embed(c_texts)]

    for i, (vw, vm, vr) in enumerate(zip(c_wrap, c_manual, c_raw, strict=True)):
        assert _cosine(vw, vm) >= 0.9999, f"Chunk fixed-1600 #{i} : wrapper != manuel"
        assert _cosine(vw, vr) < 0.9999, f"Chunk fixed-1600 #{i} : préfixe sans effet"
