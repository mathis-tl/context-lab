"""Tests locaux Option C : TF-IDF, mélange, préfixes, garde-fous et eval_option_c."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    DEFAULT_QUESTIONS_PATH,
    OPTION_C_MODELS,
    VARIANTS,
)
from rag.corpus import load_pages
from rag.embeddings import DeadlineReached, FakeEmbedder, FastembedEmbedder
from rag.eval_option_c import _check_duration_guard, run_option_c
from rag.eval_option_c import main as option_c_main
from rag.eval_retrieval import _question_hit
from rag.lexical import mix_scores, tfidf_scores


class _FakeVec:
    """Vecteur factice compatible avec .tolist() de fastembed."""

    def __init__(self, values: list[float]) -> None:
        self._values = values

    def tolist(self) -> list[float]:
        return list(self._values)


class _RecordingModel:
    """Faux modèle fastembed qui enregistre les textes reçus."""

    def __init__(self) -> None:
        self.received: list[str] = []

    def embed(self, texts: list[str]) -> list[_FakeVec]:
        self.received.extend(texts)
        return [_FakeVec([1.0, 0.0]) for _ in texts]


class _WordTokenizer:
    """Faux découpeur comptant les mots séparés par des espaces (+2 jetons spéciaux)."""

    def count_tokens(self, text: str, add_special_tokens: bool = False) -> int:
        n = len(text.split())
        return n + (2 if add_special_tokens else 0)


def _make_stub_embedder(
    max_tokens: int = 10,
    query_prefix: str = "query: ",
    doc_prefix: str = "passage: ",
) -> tuple[FastembedEmbedder, _RecordingModel]:
    """Construit un FastembedEmbedder sans charger fastembed ni modèle sur disque."""
    emb = object.__new__(FastembedEmbedder)
    rec = _RecordingModel()
    emb.model_name = "stub-model"
    emb.cache_dir = Path(".cache/stub")
    emb.version = "0.0"
    emb.max_tokens = max_tokens
    emb.query_prefix = query_prefix
    emb.doc_prefix = doc_prefix
    emb._model = rec
    emb._tokenizer = _WordTokenizer()  # type: ignore[assignment]
    return emb, rec


def test_lexical_matches_probe_counts() -> None:
    """T-L1 : TF-IDF seul retrouve 21, 21, 25 et 23 questions sur les 40 vraies."""
    pages = load_pages(DEFAULT_PAGES_PATH)
    questions = json.loads(Path(DEFAULT_QUESTIONS_PATH).read_text(encoding="utf-8"))
    q_texts = [q["question"] for q in questions]

    attendus = {
        "fixed-400": 21,
        "fixed-800": 21,
        "fixed-1600": 25,
        "structure": 23,
    }
    obtenus: dict[str, int] = {}
    for v in VARIANTS:
        chunks = make_chunks(pages, v)
        scores = tfidf_scores(q_texts, [c["embed_text"] for c in chunks])
        hits = 0
        for q, row in zip(questions, scores, strict=True):
            top5_idx = sorted(range(len(chunks)), key=lambda i: row[i], reverse=True)[:5]
            hits += int(_question_hit([chunks[i] for i in top5_idx], q))
        obtenus[v] = hits

    assert obtenus == attendus


def test_mix_scores_hand_crafted_and_zero_std() -> None:
    """T-L2 : mix_scores sur 4 chunks calculé à la main + cas écart-type nul."""
    # Modèle : [1, 3, 5, 7] -> moy=4, var=5, std=sqrt(5)
    # Lex    : [2, 2, 2, 2] -> moy=2, std=0 (remplacé par 1 -> z=[0, 0, 0, 0])
    m = [[1.0, 3.0, 5.0, 7.0]]
    lex = [[2.0, 2.0, 2.0, 2.0]]
    res = mix_scores(m, lex, alpha=0.5)
    s5 = 5.0**0.5
    attendu = [0.5 * ((x - 4.0) / s5) for x in m[0]]
    assert res[0] == pytest.approx(attendu, rel=1e-9)

    # Deuxième cas : écarts non nuls des deux côtés
    m2 = [[0.0, 2.0, 4.0, 6.0]]
    lex2 = [[10.0, 0.0, 10.0, 20.0]]
    res2 = mix_scores(m2, lex2, alpha=0.5)
    # m2 : moy=3, var=5, std=sqrt(5) ; lex2 : moy=10, var=50, std=sqrt(50)
    s50 = 50.0**0.5
    attendu2 = [
        0.5 * ((x - 3.0) / s5) + 0.5 * ((y - 10.0) / s50)
        for x, y in zip(m2[0], lex2[0], strict=True)
    ]
    assert res2[0] == pytest.approx(attendu2, rel=1e-9)


def test_prefixes_embed_queries_and_documents() -> None:
    """T-P1 : embed_queries et embed_documents préfixent, embed() ne préfixe pas."""
    emb, rec = _make_stub_embedder(
        max_tokens=50,
        query_prefix="task: search result | query: ",
        doc_prefix="title: none | text: ",
    )
    emb.embed(["brut"])
    emb.embed_queries(["ma question"])
    emb.embed_documents(["mon chunk"])

    assert rec.received == [
        "brut",
        "task: search result | query: ma question",
        "title: none | text: mon chunk",
    ]


def test_max_tokens_guard_with_prefix() -> None:
    """T-M1 : texte exactement à max_tokens passe, max_tokens + 1 (préfixe inclus) échoue."""
    # doc_prefix="passage: " (1 mot), +2 jetons spéciaux => max_tokens=6 autorise 3 mots utiles.
    emb, _ = _make_stub_embedder(max_tokens=6, doc_prefix="passage: ")
    ok = emb.embed_documents(["un deux trois"])
    assert len(ok) == 1
    with pytest.raises(ValueError, match="tokens > 6"):
        emb.embed_documents(["un deux trois quatre"])


def test_duration_guard_with_injected_clock(tmp_path: Path) -> None:
    """T-G1 : garde-fou durée échoue si projeté > max_seconds et passe sinon."""
    ticks = iter([0.0, 0.0, 0.0, 1.0, 2.0, 3.0, 4.0, 5.0])

    def _slow_clock() -> float:
        return next(ticks, 10.0)

    # 32 textes en 1.0 s -> 660 textes projetés en 20.625 s > 10 s
    with pytest.raises(RuntimeError, match="Garde-fou durée dépassé"):
        run_option_c(
            model_key="e5",
            cache_path=tmp_path / "cache1.json",
            out_path=tmp_path / "out1.json",
            max_seconds=10.0,
            probe_batch=32,
            embedder=FakeEmbedder(),
            clock=_slow_clock,
        )

    # Vérifie aussi le code de sortie non nul via CLI quand la durée projetée dépasse
    ticks_cli = iter([0.0, 0.0, 0.0, 1.0, 2.0])
    with (
        patch("rag.eval_option_c.FastembedEmbedder", return_value=FakeEmbedder()),
        patch("rag.eval_option_c.ModelTokenizer.from_fastembed") as mock_tok,
        patch("rag.eval_option_c.time.monotonic", side_effect=lambda: next(ticks_cli, 10.0)),
        patch.object(
            sys,
            "argv",
            [
                "rag.eval_option_c",
                "--model",
                "e5",
                "--cache",
                str(tmp_path / "cache_cli.json"),
                "--out",
                str(tmp_path / "out_cli.json"),
                "--max-seconds",
                "10",
                "--probe-batch",
                "32",
            ],
        ),
    ):
        mock_tok.return_value.tokenize = lambda s: s.split()
        with pytest.raises(SystemExit) as exc:
            option_c_main()
        assert exc.value.code != 0

    # Sous le plafond : passe
    ticks_ok = iter([0.0, 0.0, 0.0, 0.1, 0.2, 0.3, 0.4, 0.5])
    res = run_option_c(
        model_key="e5",
        cache_path=tmp_path / "cache2.json",
        out_path=tmp_path / "out2.json",
        max_seconds=600.0,
        probe_batch=32,
        embedder=FakeEmbedder(),
        clock=lambda: next(ticks_ok, 1.0),
    )
    assert res["model_key"] == "e5"


def test_eval_option_c_end_to_end_fake_embedder(tmp_path: Path) -> None:
    """T-E1 : eval_option_c complet avec FakeEmbedder produit un JSON conforme."""
    out_file = tmp_path / "option-c-gemma.json"
    cache_file = tmp_path / "cache.json"
    rapport = run_option_c(
        model_key="gemma",
        cache_path=cache_file,
        out_path=out_file,
        max_seconds=600.0,
        probe_batch=32,
        embedder=FakeEmbedder(),
    )

    assert out_file.exists()
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["model"] == OPTION_C_MODELS["gemma"]["model"]
    assert data["window_unit"] == "chunk entier"
    assert data["budget"]["calls"] == 0
    assert data["budget"]["estimated_tokens"] == 0
    assert data["budget"]["total_texts"] == 660
    assert set(data["durations_s"]) == {"load_model", "embed_documents", "embed_queries", "total"}
    assert set(data["tokens_agent"]) == set(VARIANTS)

    for v in VARIANTS:
        v_data = data["variants"][v]
        assert set(v_data["rankings"]) == {"model", "lexical", "mix"}
        for r_name, r_data in v_data["rankings"].items():
            assert len(r_data["hits_at_5"]) == 40, f"{v}/{r_name}"
            assert set(r_data["recall"]) == {"1", "3", "5", "10"}
            assert set(r_data["by_type"]) == {"single", "multi"}
            assert len(r_data["recall5_ci95"]) == 2
            # 55 ancres au total -> passage_recall_at_5 * 55 doit être entier
            assert round(r_data["passage_recall_at_5"] * 55) / 55 == pytest.approx(
                r_data["passage_recall_at_5"], abs=1e-9
            )
    assert rapport["model_key"] == "gemma"


def test_projection_par_caracteres(tmp_path: Path) -> None:
    """H5 : projection par caractères (8 par variante) corrige le biais de > 15 % -> < 5 %."""
    # Jeu synthétique : fixed-400 a des textes courts (387 car.), les 3 autres longs (1526 car.).
    texts_by_variant = {
        "fixed-400": [f"v400_{i:03d} " + "a" * (387 - 9) for i in range(80)],
        "fixed-800": [f"v800_{i:03d} " + "b" * (773 - 9) for i in range(40)],
        "fixed-1600": [f"v1600_{i:03d} " + "c" * (1526 - 10) for i in range(40)],
        "structure": [f"struct_{i:03d} " + "d" * (681 - 10) for i in range(40)],
    }
    q_texts = [f"question_{i:03d} " + "q" * 40 for i in range(20)]
    doc_prefix = "title: none | text: "
    query_prefix = "task: search result | query: "

    rate = 0.001  # 1 ms par caractère (préfixe inclus)
    now = [0.0]

    class _CharTimedEmbedder(FakeEmbedder):
        def embed(self, texts):
            now[0] += sum(len(t) for t in texts) * rate
            return super().embed(texts)

    emb = _CharTimedEmbedder()
    emb.doc_prefix = doc_prefix
    emb.query_prefix = query_prefix

    all_prefixed_chars = sum(
        len(f"{doc_prefix}{t}") for ts in texts_by_variant.values() for t in ts
    ) + sum(len(f"{query_prefix}{q}") for q in q_texts)
    true_total_seconds = all_prefixed_chars * rate

    # Ancienne méthode (32 premiers textes de fixed-400 projetés par nombre de textes) :
    first_32_chars = sum(len(f"{doc_prefix}{t}") for t in texts_by_variant["fixed-400"][:32])
    old_projected = (first_32_chars * rate / 32) * (
        sum(len(ts) for ts in texts_by_variant.values()) + len(q_texts)
    )
    old_error = abs(old_projected - true_total_seconds) / true_total_seconds
    assert old_error > 0.15

    # Nouvelle méthode : échantillon réparti (8 par variante) et projection par caractères.
    # On passe un max_seconds juste sous la vraie durée si besoin, ou on capture la valeur
    # projetée via un max_seconds très grand puis via le message d'erreur pour vérifier < 5 %.
    vec_cache: dict[str, list[float]] = {}
    with pytest.raises(RuntimeError, match="Garde-fou durée dépassé") as exc:
        _check_duration_guard(
            texts_by_variant=texts_by_variant,
            q_texts=q_texts,
            embedder=emb,
            vec_cache=vec_cache,
            max_tokens=2048,
            doc_prefix=doc_prefix,
            query_prefix=query_prefix,
            probe_batch=32,
            max_seconds=0.01,
            clock=lambda: now[0],
        )
    # Extrait la durée projetée du message : "... : <proj>s projetées ..."
    msg = str(exc.value)
    proj_str = msg.split(":")[1].split("s projetées")[0].strip()
    new_projected = float(proj_str)
    new_error = abs(new_projected - true_total_seconds) / true_total_seconds
    assert new_error < 0.05


def test_option_c_deadline_exits_code_3(tmp_path: Path) -> None:
    """Option C CLI sort avec le code 3 sur DeadlineReached."""
    with (
        patch("rag.eval_option_c.run_option_c", side_effect=DeadlineReached("stop")),
        patch.object(
            sys,
            "argv",
            [
                "rag.eval_option_c",
                "--model",
                "gemma",
                "--deadline-seconds",
                "1",
            ],
        ),
    ):
        with pytest.raises(SystemExit) as exc:
            option_c_main()
        assert exc.value.code == 3
