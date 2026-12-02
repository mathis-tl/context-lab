"""Tests unitaires pour rag/embeddings.py (fenêtres, normalisation, FakeEmbedder, cache)."""

import math

import pytest

from rag.config import FAKE_EMBEDDING_DIM, WINDOW_OVERLAP, WINDOW_TOKENS
from rag.embeddings import (
    FakeEmbedder,
    embed_in_batches,
    make_windows,
    normalize,
)


def test_normalize_unit_length():
    v = normalize([3.0, 4.0])
    assert math.isclose(sum(x * x for x in v), 1.0, rel_tol=1e-6)
    assert math.isclose(v[0], 0.6, rel_tol=1e-6)
    assert math.isclose(v[1], 0.8, rel_tol=1e-6)


def test_normalize_zero_raises():
    with pytest.raises(ValueError):
        normalize([0.0, 0.0, 0.0])


def test_fake_embedder_deterministic_and_normalized():
    emb = FakeEmbedder()
    v1 = emb.embed(["L'arbitre siffle hors-jeu"])[0]
    v2 = emb.embed(["L'arbitre siffle hors-jeu"])[0]
    v3 = emb.embed(["Coup franc direct dans la surface"])[0]
    assert len(v1) == FAKE_EMBEDDING_DIM
    assert v1 == v2
    assert v1 != v3
    assert math.isclose(sum(x * x for x in v1), 1.0, rel_tol=1e-6)


def test_make_windows_300_tokens_step_96():
    # Cas à la main : 300 tokens avec fenêtre 128 et chevauchement 32 (pas 96)
    texte = " ".join(f"tok{i}" for i in range(300))
    fenetres = make_windows(texte, window_tokens=WINDOW_TOKENS, overlap=WINDOW_OVERLAP)
    assert [(d, f) for d, f, _ in fenetres] == [(0, 128), (96, 224), (192, 300)]
    assert len(fenetres[0][2].split()) == 128
    assert len(fenetres[2][2].split()) == 108


def test_make_windows_100_tokens_single_window():
    # Cas à la main : texte court de 100 tokens -> 1 seule fenêtre
    texte = " ".join(f"tok{i}" for i in range(100))
    fenetres = make_windows(texte, window_tokens=WINDOW_TOKENS, overlap=WINDOW_OVERLAP)
    assert len(fenetres) == 1
    assert fenetres[0][0] == 0
    assert fenetres[0][1] == 100
    assert fenetres[0][2] == texte


def test_make_windows_invalid_params():
    with pytest.raises(ValueError):
        make_windows("un deux", window_tokens=0, overlap=0)
    with pytest.raises(ValueError):
        make_windows("un deux", window_tokens=10, overlap=10)


def test_embed_in_batches_cache_zero_recompute():
    # Une relance sans changement doit calculer 0 vecteur.
    emb = FakeEmbedder()
    cache: dict[str, list[float]] = {}
    textes = ["alpha beta", "gamma delta", "alpha beta"]

    vecs1, stats1 = embed_in_batches(textes, emb, batch_size=2, cache=cache)
    assert len(vecs1) == 3
    assert vecs1[0] == vecs1[2]
    assert stats1["computed"] == 2
    assert stats1["cached"] == 1

    vecs2, stats2 = embed_in_batches(textes, emb, batch_size=2, cache=cache)
    assert vecs2 == vecs1
    assert stats2["computed"] == 0
    assert stats2["cached"] == 3
