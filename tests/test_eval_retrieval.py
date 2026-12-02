"""Tests unitaires pour rag/eval_retrieval.py (ancres, deux modes recall@k, bootstrap, verdict)."""

import json
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

from rag.embeddings import FakeEmbedder, load_vector_cache
from rag.eval_retrieval import (
    agent_tokens_estimate,
    bootstrap_ci,
    chunk_hits_anchor,
    evaluate_variant,
    paired_bootstrap_diff,
    run_evaluation,
    switch_verdict,
)
from rag.eval_retrieval import (
    main as eval_retrieval_main,
)


def test_chunk_hits_anchor_normalizes_and_strips_strike():
    chunk_text = "L’arbitre accorde ~~un coup franc~~ indirect."
    anchor = "l'arbitre accorde un coup franc indirect"
    assert chunk_hits_anchor(chunk_text, anchor)


def test_evaluate_variant_whole_chunk_single_row(tmp_path: Path):
    emb = FakeEmbedder(dim=64)
    mots_avant = [f"mot{i}" for i in range(124)]
    ancre_mots = ["remise", "en", "jeu", "rapide", "touche", "ligne", "mediane", "drapeau"]
    mots_apres = [f"fin{i}" for i in range(80)]
    texte = " ".join(mots_avant + ancre_mots + mots_apres)
    ancre = " ".join(ancre_mots)

    chunk = {
        "id": "fixed-1600-0001",
        "variant": "fixed-1600",
        "text": texte,
        "embed_text": texte,
        "page_start": 130,
        "page_end": 130,
        "section": "Rentrée de touche",
        "n_chars": len(texte),
        "n_struck_chars": 0,
    }
    chunk_distracteur = {
        "id": "fixed-1600-0002",
        "variant": "fixed-1600",
        "text": " ".join(["distracteur"] * 150),
        "embed_text": " ".join(["distracteur"] * 150),
        "page_start": 131,
        "page_end": 131,
        "section": "Autre",
        "n_chars": 150 * 12,
        "n_struck_chars": 0,
    }

    questions = [
        {
            "id": "q_test",
            "type": "single",
            "question": ancre,
            "needs": [{"page": 130, "anchor": ancre}],
        }
    ]

    res = evaluate_variant(
        variant="fixed-1600",
        chunks=[chunk_distracteur, chunk],
        questions=questions,
        embedder=emb,
        db_path=tmp_path / "fixed-1600.sqlite",
        ks=(1,),
    )
    assert res["n_chunks"] == 2
    assert res["n_windows"] == 2
    assert res["all_windows"]["recall"][1] == 1.0
    assert res["first_window"]["recall"][1] == 1.0


def test_bootstrap_and_switch_verdict():
    low, high = bootstrap_ci([1.0, 1.0, 0.0, 1.0], n_resamples=200, seed=0)
    assert 0.0 <= low <= high <= 1.0

    mean_d, d_low, _d_high = paired_bootstrap_diff([1.0] * 20, [0.0] * 20, n_resamples=200, seed=0)
    assert mean_d == 1.0
    assert d_low > 0.0

    # Cas (a) : fixed-1600 dépasse fixed-400 de >= 10 pts et CI > 0
    verdict_a = switch_verdict(
        recall5_by_variant={"fixed-400": 0.70, "fixed-1600": 0.90},
        per_question_hits_5={
            "fixed-400": [1.0] * 28 + [0.0] * 12,
            "fixed-1600": [1.0] * 36 + [0.0] * 4,
        },
    )
    assert verdict_a["switch"] is True

    # Cas (b) : meilleur recall@5 < 0.80
    verdict_b = switch_verdict(
        recall5_by_variant={"fixed-400": 0.75, "fixed-1600": 0.75},
        per_question_hits_5={
            "fixed-400": [1.0] * 30 + [0.0] * 10,
            "fixed-1600": [1.0] * 30 + [0.0] * 10,
        },
    )
    assert verdict_b["switch"] is True

    # Cas stable : meilleur >= 0.80 et écart faible
    verdict_ok = switch_verdict(
        recall5_by_variant={"fixed-400": 0.85, "fixed-1600": 0.85},
        per_question_hits_5={
            "fixed-400": [1.0] * 34 + [0.0] * 6,
            "fixed-1600": [1.0] * 34 + [0.0] * 6,
        },
    )
    assert verdict_ok["switch"] is False


def test_agent_tokens_estimate():
    chunks = [{"text": "a b c d"}, {"text": "e f g h i j"}]  # 4 et 6 tokens -> médiane 5
    est = agent_tokens_estimate(chunks, ks=(1, 5))
    assert est == {1: 5, 5: 25}


def test_run_evaluation_fake_embedder_writes_window_unit_mots(tmp_path: Path):
    pages_path = tmp_path / "pages.jsonl"
    pages_path.write_text(
        json.dumps(
            {
                "page": 117,
                "lines": [
                    {"text": "Loi 11 Hors-jeu", "level": 1},
                    {"text": "Un joueur est en position de hors-jeu.", "level": 0},
                ],
            }
        )
        + "\n",
        encoding="utf-8",
    )
    questions_path = tmp_path / "questions.json"
    questions_path.write_text(
        json.dumps(
            [
                {
                    "id": "q1",
                    "type": "single",
                    "question": "Quand un joueur est-il hors-jeu ?",
                    "needs": [{"page": 117, "anchor": "position de hors-jeu"}],
                }
            ]
        ),
        encoding="utf-8",
    )
    out_path = tmp_path / "embed-eval.json"
    rapport = run_evaluation(
        pages_path=pages_path,
        questions_path=questions_path,
        index_dir=tmp_path / "index",
        out_path=out_path,
        cache_path=tmp_path / "vectors.json",
        use_fastembed=False,
    )
    assert rapport["window_unit"] == "mots"
    saved = json.loads(out_path.read_text(encoding="utf-8"))
    assert saved["window_unit"] == "mots"


def test_eval_retrieval_deadline_exits_code_3_and_saves_cache(tmp_path: Path):
    cache_path = tmp_path / "vectors.json"
    out_path = tmp_path / "embed-eval.json"
    # t0=0.0, tv0=1.0, 1er lot à t=2.0, puis 6.0 (>= 5.0) au 2e lot.
    ticks = iter([0.0, 1.0, 2.0, 6.0, 6.0])
    with (
        patch("rag.eval_retrieval.time.monotonic", side_effect=lambda: next(ticks, 10.0)),
        patch.object(
            sys,
            "argv",
            [
                "rag.eval_retrieval",
                "--cache",
                str(cache_path),
                "--out",
                str(out_path),
                "--index-dir",
                str(tmp_path / "index"),
                "--deadline-seconds",
                "5",
            ],
        ),
    ):
        with pytest.raises(SystemExit) as exc:
            eval_retrieval_main()
        assert exc.value.code == 3

    assert cache_path.exists()
    assert len(load_vector_cache(cache_path)) > 0
    assert not out_path.exists()
