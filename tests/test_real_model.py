"""Tests réels sur le modèle fastembed (exécutés uniquement avec REAL_MODEL_TESTS=1)."""

import json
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
    VARIANTS,
    WINDOW_OVERLAP,
    WINDOW_TOKENS,
)
from rag.corpus import load_pages
from rag.embeddings import FastembedEmbedder, ModelTokenizer, make_windows, normalize
from rag.eval_retrieval import chunk_hits_anchor


@pytest.fixture(scope="module")
def real_env() -> dict:
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    questions = json.loads(Path(DEFAULT_QUESTIONS_PATH).read_text(encoding="utf-8"))
    emb = FastembedEmbedder()
    tok = ModelTokenizer.from_fastembed(emb)

    def _count(text: str) -> int:
        return tok.count_tokens(text, add_special_tokens=True)

    chunks_by_variant = {v: make_chunks(pages, v) for v in VARIANTS}
    windows_by_variant = {
        v: [
            (
                c,
                make_windows(
                    c["embed_text"],
                    window_tokens=WINDOW_TOKENS,
                    overlap=WINDOW_OVERLAP,
                    offsets=tok.offsets,
                    count=_count,
                ),
            )
            for c in chunks
        ]
        for v, chunks in chunks_by_variant.items()
    }
    return {
        "emb": emb,
        "tok": tok,
        "count": _count,
        "questions": questions,
        "windows_by_variant": windows_by_variant,
    }


def test_real_r1_all_windows_under_128_tokens(real_env: dict) -> None:
    count_fn = real_env["count"]
    for variant, items in real_env["windows_by_variant"].items():
        for chunk, wins in items:
            assert wins, f"{variant} {chunk['id']} : aucune fenêtre"
            for _, _, w_text in wins:
                n_tok = count_fn(w_text)
                assert n_tok <= 128, f"{variant} {chunk['id']} : {n_tok} tokens > 128"


def test_real_r2_all_chunks_full_token_coverage(real_env: dict) -> None:
    tok = real_env["tok"]
    for variant, items in real_env["windows_by_variant"].items():
        for chunk, wins in items:
            n_tok = len(tok.offsets(chunk["embed_text"]))
            couverts: set[int] = set()
            for debut, fin, _ in wins:
                couverts.update(range(debut, fin))
            assert couverts == set(range(n_tok)), f"{variant} {chunk['id']} : trou de couverture"


def test_real_r3_all_55_anchors_preserved_in_windows(real_env: dict) -> None:
    questions = real_env["questions"]
    ancres = [need["anchor"] for q in questions for need in q.get("needs", [])]
    assert len(ancres) == 55
    for variant, items in real_env["windows_by_variant"].items():
        all_win_texts = [w_text for _, wins in items for _, _, w_text in wins]
        for ancre in ancres:
            assert any(
                chunk_hits_anchor(w_text, ancre) for w_text in all_win_texts
            ), f"{variant} : ancre absente des fenêtres : {ancre!r}"


def test_truncation_point_matches_model(real_env: dict) -> None:
    emb = real_env["emb"]
    tok = real_env["tok"]

    texte_long = ""
    offs_long: list[tuple[int, int]] = []
    for items in real_env["windows_by_variant"].values():
        for chunk, _ in items:
            offs = tok.offsets(chunk["embed_text"])
            if len(offs) > 200:
                texte_long = chunk["embed_text"]
                offs_long = offs
                break
        if texte_long:
            break
    assert texte_long, "Aucun chunk de plus de 200 tokens trouvé."

    prefixe_126 = texte_long[: offs_long[125][1]]
    prefixe_100 = texte_long[: offs_long[99][1]]

    v_long = normalize(next(iter(emb._model.embed([texte_long]))).tolist())
    v_126 = normalize(next(iter(emb._model.embed([prefixe_126]))).tolist())
    v_100 = normalize(next(iter(emb._model.embed([prefixe_100]))).tolist())

    sim_126 = sum(a * b for a, b in zip(v_long, v_126, strict=True))
    sim_100 = sum(a * b for a, b in zip(v_long, v_100, strict=True))

    assert sim_126 >= 0.9999, f"Similarité 126 tokens trop faible : {sim_126}"
    assert sim_100 < 0.9999, f"Contrôle négatif 100 tokens trop élevé : {sim_100}"
