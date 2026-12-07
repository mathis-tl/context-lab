"""Tests unitaires pour la sonde de scores de pertinence M5b1."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from lab.relevance_probe import (
    compute_relevance_scores,
    main,
    parse_history_queries,
    simulate_context_order,
)
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages
from rag.embeddings import FakeEmbedder

CONTEXTS_PATH = Path("data/eval/m3-repondre-contexts.json")
QUESTIONS_M3_PATH = Path("data/questions-m3.json")
IMPORTANCE_PATH = Path("data/eval/m4-chunk-importance.json")


def test_parse_history_all_contexts() -> None:
    """Vérifie l'extraction des 53 requêtes sur les 30 contextes et le rejet de lire_page."""
    contexts = json.loads(CONTEXTS_PATH.read_text(encoding="utf-8"))
    total_queries = 0
    planifier_count = 0

    for qid, entry in contexts["questions"].items():
        history_segs = [seg for seg in entry["segments"] if seg["type"] == "history"]
        assert len(history_segs) == 1, f"{qid} : attendu 1 segment history"
        raw_text = history_segs[0]["text"]
        lines = [line for line in raw_text.splitlines() if line.strip()]
        assert lines[1].startswith("planifier: "), f"{qid} : planifier attendu en tête"

        queries = parse_history_queries(raw_text)
        assert len(queries) == len(lines) - 1
        assert all(isinstance(q, str) and q for q in queries)
        total_queries += len(queries)
        planifier_count += 1

    assert len(contexts["questions"]) == 30
    assert planifier_count == 30
    assert total_queries == 53

    bad_history = (
        "Historique des recherches :\n"
        "planifier: hors-jeu\n"
        "outil: lire_page(3)\n\n"
    )
    with pytest.raises(ValueError):
        parse_history_queries(bad_history)


def test_simulated_order_fake_embedder() -> None:
    """Vérifie la fusion sans doublon des top-k et l'ajout conditionnel du distracteur."""
    chunk_vecs_by_id = {
        "c1": [1.0, 0.0, 0.0, 0.0],
        "c2": [0.9, 0.43588989, 0.0, 0.0],
        "c3": [0.8, 0.0, 0.6, 0.0],
        "c4": [0.0, 1.0, 0.0, 0.0],
        "c5": [0.0, 0.0, 1.0, 0.0],
        "c_dist": [0.0, 0.0, 0.0, 1.0],
    }
    # Requête 1 -> c1 (1.0), c2 (0.9) ; Requête 2 -> c4 (1.0), c2 (0.436) puis c1/c3/c5/c_dist (0.0)
    q1 = [1.0, 0.0, 0.0, 0.0]
    q2 = [0.0, 1.0, 0.0, 0.0]

    # Cas 1 : distracteur absent du top-2 de q1 -> ajouté juste après le top-2 de q1,
    # puis top-2 de q2 (c4, c2 déjà vu -> c4 seulement).
    order_with_injected_dist = simulate_context_order(
        query_vecs=[q1, q2],
        chunk_vecs_by_id=chunk_vecs_by_id,
        distractor_id="c_dist",
        k=2,
    )
    assert order_with_injected_dist == ["c1", "c2", "c_dist", "c4"]

    # Cas 2 : distracteur déjà récupéré dans le top-2 de q1 -> pas d'ajout en double.
    chunk_vecs_dist_hit = dict(chunk_vecs_by_id)
    chunk_vecs_dist_hit["c_dist"] = [0.95, 0.0, 0.0, 0.3122499]
    order_with_retrieved_dist = simulate_context_order(
        query_vecs=[q1, q2],
        chunk_vecs_by_id=chunk_vecs_dist_hit,
        distractor_id="c_dist",
        k=2,
    )
    assert order_with_retrieved_dist == ["c1", "c_dist", "c4", "c2"]


def test_relevance_scores_shape_fake() -> None:
    """Vérifie la structure et les bornes de compute_relevance_scores avec FakeEmbedder."""
    contexts = json.loads(CONTEXTS_PATH.read_text(encoding="utf-8"))
    questions = json.loads(QUESTIONS_M3_PATH.read_text(encoding="utf-8"))
    importance = json.loads(IMPORTANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    embedder = FakeEmbedder()
    result = compute_relevance_scores(contexts, questions, importance, chunks_by_id, embedder)

    assert result["modele"] == embedder.model_name
    assert isinstance(result["nb_reproduits"], int)
    assert 0 <= result["nb_reproduits"] <= 30
    assert len(result["questions"]) == 30

    total_chunks = 0
    for q in questions:
        qid = str(q["id"])
        q_entry = result["questions"][qid]
        assert isinstance(q_entry["requetes"], list) and len(q_entry["requetes"]) >= 1
        assert isinstance(q_entry["reproduction"], bool)
        assert isinstance(q_entry["ordre_simule"], list)

        imp_chunks = importance["questions"][qid]["chunks"]
        assert len(q_entry["chunks"]) == len(imp_chunks)

        for idx, (chunk_out, chunk_imp) in enumerate(
            zip(q_entry["chunks"], imp_chunks, strict=True)
        ):
            total_chunks += 1
            assert chunk_out["chunk_id"] == chunk_imp["chunk_id"]
            assert chunk_out["rang"] == idx
            assert chunk_out["distracteur"] == chunk_imp["distracteur"]
            assert chunk_out["statut"] == chunk_imp["statut"]
            assert chunk_out["delta"] == chunk_imp["delta"]
            assert chunk_out["tokens"] == chunk_imp["tokens"]
            assert -1.0 <= chunk_out["score_question"] <= 1.0
            assert len(chunk_out["scores_requetes"]) == len(q_entry["requetes"])
            assert all(-1.0 <= s <= 1.0 for s in chunk_out["scores_requetes"])
            assert chunk_out["score_max_requetes"] == max(chunk_out["scores_requetes"])

    assert total_chunks == 225


def test_relevance_probe_cli_exit_codes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie le code 0 avec --fake et le code 1 sans --fake si nb_reproduits < 30."""
    out_fake = tmp_path / "fake.json"
    rc_fake = main(["--fake", "--out", str(out_fake)])
    assert rc_fake == 0
    assert out_fake.is_file()
    data_fake = json.loads(out_fake.read_text(encoding="utf-8"))
    assert data_fake["nb_reproduits"] < 30

    monkeypatch.setattr("lab.relevance_probe.FastembedEmbedder", lambda **_: FakeEmbedder())
    out_real = tmp_path / "real.json"
    rc_real = main(["--out", str(out_real)])
    assert rc_real == 1
    assert out_real.is_file()
