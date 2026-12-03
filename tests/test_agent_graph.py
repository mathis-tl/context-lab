"""Tests unitaires du graphe LangGraph et des garde-fous (M2)."""

from __future__ import annotations

import json
from pathlib import Path

from agent.config import MAX_TOURS
from agent.graph import build_agent_graph, parse_json_tolerant, run_question
from agent.llm import CachedLLMClient, FakeLLM
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH, VARIANTS
from rag.corpus import load_pages
from rag.embeddings import FakeEmbedder, embed_in_batches
from rag.store import build_index


def _build_test_index(tmp_path: Path) -> tuple[Path, dict[int, str], FakeEmbedder]:
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    pages_by_num = {
        int(p["page"]): "\n".join(line["text"] for line in p["lines"]) for p in pages
    }
    chunks = make_chunks(pages, "fixed-1600")
    emb = FakeEmbedder()
    vecs, _ = embed_in_batches([c["embed_text"] for c in chunks], emb)
    window_vectors = [(c["id"], 0, v) for c, v in zip(chunks, vecs, strict=True)]
    db_path = build_index(tmp_path / "index.sqlite", chunks, window_vectors, emb.dim)
    return db_path, pages_by_num, emb


def test_analyseur_json_tolerant() -> None:
    """H3 : analyseur tolérant (clôtures ```json, texte autour, JSON nu, invalide)."""
    assert parse_json_tolerant('{"assez": true}') == {"assez": True}
    assert parse_json_tolerant('```json\n{"assez": false}\n```') == {"assez": False}
    assert parse_json_tolerant('Voici :\n{"requete": "corner"}\nFin.') == {"requete": "corner"}
    assert parse_json_tolerant("pas du json du tout") is None
    assert parse_json_tolerant("[1, 2, 3]") is None


def test_boucle_bornee(tmp_path: Path) -> None:
    """H6 : FakeLLM répond toujours assez=False -> exactement MAX_TOURS outils, <= 5 appels."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    first_page = min(pages_by_num)
    responses = [
        '{"requete": "hors-jeu"}',
        json.dumps({"assez": False, "action": "lire_page", "requete": None, "page": first_page}),
        json.dumps({"assez": False, "action": "chercher", "requete": "position hors-jeu", "page": None}),
        json.dumps({"assez": False, "action": "lire_page", "requete": None, "page": first_page}),
        json.dumps({"reponse": "Réponse finale.", "sources": ["source-inventee"]}),
    ]
    fake = FakeLLM(responses)
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=fake,
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir)
    state = run_question(graph, "q01", "Qu'est-ce qu'un hors-jeu ?")

    assert state["tours"] == MAX_TOURS
    assert state["reponse"] == "Réponse finale."
    assert state["sources"] == []
    assert len(state["trace_ids"]) <= 5
    assert fake.call_count <= 5

    last_trace = json.loads((traces_dir / f"{state['trace_ids'][-1]}.json").read_text(encoding="utf-8"))
    assert last_trace["sources_invalides"] == ["source-inventee"]


def test_repli_si_json_illisible(tmp_path: Path) -> None:
    """H3 : FakeLLM renvoie du texte non JSON partout -> le graphe termine avec parse_error=True."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    fake = FakeLLM(["texte brut non json"] * 10)
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=fake,
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir)
    state = run_question(graph, "q02", "Quelle est la taille du but ?")

    assert state["reponse"] == "texte brut non json"
    assert state["sources"] == []
    assert len(state["trace_ids"]) == 6  # planifier, evaluer, repondre (2 essais chacun)
    for tid in state["trace_ids"]:
        tr = json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
        assert tr["parse_error"] is True
        assert "".join(s["text"] for s in tr["segments"]) == tr["prompt"]


def test_lire_page_toutes_pages() -> None:
    """H8 : sur tous les chunks des 4 variantes, page_start..page_end existent dans pages.jsonl."""
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    pages_by_num = {int(p["page"]): p for p in pages}
    for variant in VARIANTS:
        chunks = make_chunks(pages, variant)
        assert len(chunks) > 0
        for c in chunks:
            ps = c["page_start"]
            pe = c["page_end"]
            assert isinstance(ps, int)
            assert isinstance(pe, int)
            assert ps <= pe
            for page_num in range(ps, pe + 1):
                assert page_num in pages_by_num, f"{variant} {c['id']} page {page_num} absente"
