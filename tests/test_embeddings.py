"""Tests unitaires pour rag/embeddings.py (fenêtres, normalisation, FakeEmbedder, cache)."""

import json
import math
import re
from pathlib import Path
from unittest.mock import patch

import pytest

from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
    FAKE_EMBEDDING_DIM,
    VARIANTS,
    WINDOW_OVERLAP,
    WINDOW_TOKENS,
)
from rag.corpus import load_pages
from rag.embeddings import (
    DeadlineReached,
    FakeEmbedder,
    FastembedEmbedder,
    embed_in_batches,
    load_vector_cache,
    make_fingerprint,
    make_windows,
    normalize,
    save_vector_cache,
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


def _fake_word_offsets(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in re.finditer(r"\S+", text)]


def test_make_windows_offsets_300_tokens_step_94():
    texte = " ".join(f"tok{i}" for i in range(300))
    fenetres = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_fake_word_offsets,
    )
    assert [(d, f) for d, f, _ in fenetres] == [(0, 126), (94, 220), (188, 300)]


def test_make_windows_offsets_exact_substring():
    motif = "L'arbitre  accorde un coup-franc (direct) à l'équipe,   puis siffle."
    texte = "  ".join([motif] * 4)
    fenetres = make_windows(
        texte,
        window_tokens=10,
        overlap=2,
        offsets=_fake_word_offsets,
    )
    assert len(fenetres) > 1
    for _, _, w_text in fenetres:
        assert w_text in texte


def test_make_windows_offsets_33_token_anchor_straddles_cut():
    mots_avant = [f"avant{i}" for i in range(110)]
    ancre_mots = [f"ancre{i}" for i in range(33)]
    mots_apres = [f"apres{i}" for i in range(157)]
    texte = " ".join(mots_avant + ancre_mots + mots_apres)
    ancre = " ".join(ancre_mots)

    fenetres = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_fake_word_offsets,
    )
    assert ancre not in fenetres[0][2]
    assert ancre in fenetres[1][2]


def test_fastembed_embedder_rejects_129_tokens():
    class _FakeVec:
        def __init__(self, vals: list[float]) -> None:
            self._vals = vals

        def tolist(self) -> list[float]:
            return self._vals

    class _FakeOnnxModel:
        def embed(self, texts: list[str]) -> list[_FakeVec]:
            return [_FakeVec([1.0, 0.0]) for _ in texts]

    class _FakeTokenizer:
        def count_tokens(self, text: str, add_special_tokens: bool = False) -> int:
            return len(text.split()) + (2 if add_special_tokens else 0)

    emb = FastembedEmbedder.__new__(FastembedEmbedder)
    emb.model_name = "fake-minilm"
    emb.version = "0"
    emb.max_tokens = 128
    emb._model = _FakeOnnxModel()
    emb._tokenizer = _FakeTokenizer()

    texte_129 = " ".join(f"w{i}" for i in range(127))
    with pytest.raises(ValueError, match="129"):
        emb.embed([texte_129])

    texte_128 = " ".join(f"w{i}" for i in range(126))
    vecs = emb.embed([texte_128])
    assert len(vecs) == 1


def _midword_offsets(text: str) -> list[tuple[int, int]]:
    # Découpe sur les espaces, mais sépare "mot<N>sub<M>" en deux tokens contigus.
    spans: list[tuple[int, int]] = []
    for m in re.finditer(r"\S+", text):
        s, e = m.span()
        tok = m.group(0)
        idx = tok.find("sub")
        if idx > 0:
            spans.append((s, s + idx))
            spans.append((s + idx, e))
        else:
            spans.append((s, e))
    return spans


def _midword_count(text: str) -> int:
    # Simule une retokenisation qui ajoute 1 token si le texte commence au milieu d'un mot.
    extra = 1 if text.startswith("sub") else 0
    return len(_midword_offsets(text)) + 2 + extra


def test_make_windows_t1_midword_retokenize_stays_under_128():
    mots = [f"mot{i}" for i in range(300)]
    # Le token 94 (début de la 2e fenêtre) est "sub94" collé à "mot93".
    mots[93] = "mot93sub94"
    del mots[94]
    texte = " ".join(mots)

    sans_count = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_midword_offsets,
    )
    assert any(_midword_count(w) > 128 for _, _, w in sans_count)

    avec_count = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_midword_offsets,
        count=_midword_count,
    )
    assert all(_midword_count(w) <= 128 for _, _, w in avec_count)


def test_make_windows_t2_count_under_128_various_texts():
    mots_mid = [f"mot{i}" for i in range(320)]
    mots_mid[93] = "mot93sub94"
    del mots_mid[94]
    mots_mid[187] = "mot187sub188"
    del mots_mid[188]
    textes = [
        " ".join(f"tok{i}" for i in range(100)),  # court, frontière de mot
        " ".join(f"tok{i}" for i in range(350)),  # long, frontière de mot
        " ".join(mots_mid),  # coupures en milieu de mot
    ]
    for texte in textes:
        fenetres = make_windows(
            texte,
            window_tokens=WINDOW_TOKENS,
            overlap=WINDOW_OVERLAP,
            offsets=_midword_offsets,
            count=_midword_count,
        )
        assert fenetres
        for _, _, w_text in fenetres:
            assert _midword_count(w_text) <= 128


def test_make_windows_t3_impossible_count_raises_value_error():
    texte_long = " ".join(f"tok{i}" for i in range(200))
    with pytest.raises(ValueError):
        make_windows(
            texte_long,
            window_tokens=WINDOW_TOKENS,
            overlap=WINDOW_OVERLAP,
            offsets=_fake_word_offsets,
            count=lambda _: 999,
        )

    texte_court = " ".join(f"tok{i}" for i in range(10))
    with pytest.raises(ValueError):
        make_windows(
            texte_court,
            window_tokens=WINDOW_TOKENS,
            overlap=WINDOW_OVERLAP,
            offsets=_fake_word_offsets,
            count=lambda _: 999,
        )


def test_make_windows_t4_full_coverage_and_hole_raises():
    mots = [f"mot{i}" for i in range(600)]
    mots[93] = "mot93sub94"
    del mots[94]
    texte = " ".join(mots)
    fenetres = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_midword_offsets,
        count=_midword_count,
    )
    couverts: set[int] = set()
    for d, f, _ in fenetres:
        couverts.update(range(d, f))
    assert couverts == set(range(600))

    # Cas qui provoquerait un trou : window_tokens=10, overlap=2 -> content=8, pas=6.
    # Si count > 10 dès qu'il y a plus de 5 mots, fin devrait descendre à <= debut + 5 < debut + 6.
    texte_trou = " ".join(f"w{i}" for i in range(20))
    with pytest.raises(ValueError):
        make_windows(
            texte_trou,
            window_tokens=10,
            overlap=2,
            offsets=_fake_word_offsets,
            count=lambda s: 20 if len(s.split()) > 5 else 7,
        )


def test_make_windows_t5_exact_substring_with_count():
    mots = [f"mot{i}" for i in range(300)]
    mots[93] = "mot93sub94"
    del mots[94]
    texte = "  ".join(mots)
    fenetres = make_windows(
        texte,
        window_tokens=WINDOW_TOKENS,
        overlap=WINDOW_OVERLAP,
        offsets=_midword_offsets,
        count=_midword_count,
    )
    assert fenetres
    for _, _, w_text in fenetres:
        assert w_text in texte


def test_fingerprint_differs_on_model_prefix_or_max_tokens():
    fp_gemma_doc = make_fingerprint(
        EMBEDDING_MODEL,
        "0.9.1",
        EMBEDDING_MAX_TOKENS,
        0,
        "texte identique",
        prefix=EMBEDDING_DOC_PREFIX,
    )
    fp_gemma_query = make_fingerprint(
        EMBEDDING_MODEL,
        "0.9.1",
        EMBEDDING_MAX_TOKENS,
        0,
        "texte identique",
        prefix=EMBEDDING_QUERY_PREFIX,
    )
    fp_minilm = make_fingerprint(
        "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
        "0.9.1",
        128,
        32,
        "texte identique",
        prefix="",
    )
    assert fp_gemma_doc != fp_gemma_query
    assert fp_gemma_doc != fp_minilm
    assert fp_gemma_query != fp_minilm


def test_fastembed_embedder_rejects_above_max_tokens():
    class _FakeVec:
        def __init__(self, vals: list[float]) -> None:
            self._vals = vals

        def tolist(self) -> list[float]:
            return self._vals

    class _FakeOnnxModel:
        def embed(self, texts: list[str]) -> list[_FakeVec]:
            return [_FakeVec([1.0, 0.0]) for _ in texts]

    class _FakeTokenizer:
        def count_tokens(self, text: str, add_special_tokens: bool = False) -> int:
            return len(text.split()) + (2 if add_special_tokens else 0)

    emb = FastembedEmbedder.__new__(FastembedEmbedder)
    emb.model_name = EMBEDDING_MODEL
    emb.version = "0.9.1"
    emb.max_tokens = EMBEDDING_MAX_TOKENS
    emb.query_prefix = EMBEDDING_QUERY_PREFIX
    emb.doc_prefix = EMBEDDING_DOC_PREFIX
    emb._model = _FakeOnnxModel()
    emb._tokenizer = _FakeTokenizer()

    trop_long = " ".join(f"w{i}" for i in range(EMBEDDING_MAX_TOKENS - 1))
    with pytest.raises(ValueError, match=str(EMBEDDING_MAX_TOKENS + 1)):
        emb.embed([trop_long])


def test_deadline_sauvegarde_les_lots_termines(tmp_path: Path):
    """H1 : DeadlineReached laisse sur disque exactement les vecteurs des lots terminés."""
    texts = [f"texte numero {i}" for i in range(10)]
    emb = FakeEmbedder()
    cache_path = tmp_path / "vectors.json"
    cache: dict[str, list[float]] = {}
    # 5 lots de 2 ; l'horloge passe à 3.0 au 4e lot (>= deadline 3.0).
    ticks = iter([0.0, 1.0, 2.0, 3.0])

    with pytest.raises(DeadlineReached):
        embed_in_batches(
            texts,
            emb,
            batch_size=2,
            cache=cache,
            on_batch=lambda c: save_vector_cache(cache_path, c),
            deadline=3.0,
            clock=lambda: next(ticks),
        )

    reloaded = load_vector_cache(cache_path)
    expected_keys = [
        make_fingerprint(emb.model_name, emb.version, WINDOW_TOKENS, WINDOW_OVERLAP, t)
        for t in texts[:6]
    ]
    assert list(reloaded.keys()) == expected_keys
    assert reloaded == {k: emb.embed([t])[0] for k, t in zip(expected_keys, texts[:6], strict=True)}


def test_reprise_ne_recalcule_que_le_reste(tmp_path: Path):
    """H2 : une relance après arrêt ne recalcule que les textes manquants."""
    texts = [f"texte reprise {i}" for i in range(10)]
    emb = FakeEmbedder()
    cache_path = tmp_path / "vectors.json"
    cache: dict[str, list[float]] = {}
    ticks = iter([0.0, 1.0, 2.0, 3.0])

    with pytest.raises(DeadlineReached):
        embed_in_batches(
            texts,
            emb,
            batch_size=2,
            cache=cache,
            on_batch=lambda c: save_vector_cache(cache_path, c),
            deadline=3.0,
            clock=lambda: next(ticks),
        )

    resumed_cache = load_vector_cache(cache_path)
    vecs, stats = embed_in_batches(texts, emb, batch_size=2, cache=resumed_cache)
    assert stats == {"computed": 4, "cached": 6}
    assert len(vecs) == 10

    vecs2, stats2 = embed_in_batches(texts, emb, batch_size=2, cache=resumed_cache)
    assert stats2 == {"computed": 0, "cached": 10}
    assert vecs2 == vecs


def test_ecriture_cache_atomique(tmp_path: Path):
    """H3 : une exception pendant l'écriture du cache ne détruit pas le JSON précédent."""
    cache_path = tmp_path / "vectors.json"
    initial = {"k0": [1.0, 0.0]}
    save_vector_cache(cache_path, initial)

    with (
        patch("rag.embeddings.json.dump", side_effect=OSError("disque plein")),
        pytest.raises(OSError, match="disque plein"),
    ):
        save_vector_cache(cache_path, {"k1": [0.0, 1.0]})

    assert json.loads(cache_path.read_text(encoding="utf-8")) == initial
    assert list(tmp_path.iterdir()) == [cache_path]


def test_reprise_corpus_complet_ordre_et_unicite(tmp_path: Path):
    """H4 : tous les textes du corpus (4 variantes + questions) sans doublon ni perte."""
    pages = load_pages(DEFAULT_PAGES_PATH)
    questions = json.loads(Path(DEFAULT_QUESTIONS_PATH).read_text(encoding="utf-8"))
    all_docs = [c["embed_text"] for v in VARIANTS for c in make_chunks(pages, v)]
    all_queries = [q["question"] for q in questions]
    all_texts = all_docs + all_queries

    emb = FakeEmbedder()
    ref_vecs, ref_stats = embed_in_batches(all_texts, emb, batch_size=64, cache={})
    unique_count = ref_stats["computed"]
    assert unique_count > 0

    cache_path = tmp_path / "corpus_cache.json"
    cache: dict[str, list[float]] = {}
    # Interrompre après 4 lots de 64 (sur ~11 lots).
    ticks = iter([0.0, 1.0, 2.0, 3.0, 10.0])
    with pytest.raises(DeadlineReached):
        embed_in_batches(
            all_texts,
            emb,
            batch_size=64,
            cache=cache,
            on_batch=lambda c: save_vector_cache(cache_path, c),
            deadline=5.0,
            clock=lambda: next(ticks),
        )

    reloaded = load_vector_cache(cache_path)
    computed_1 = len(reloaded)
    assert 0 < computed_1 < unique_count

    resumed_vecs, resumed_stats = embed_in_batches(
        all_texts, emb, batch_size=64, cache=reloaded
    )
    assert computed_1 + resumed_stats["computed"] == unique_count
    assert resumed_vecs == ref_vecs
