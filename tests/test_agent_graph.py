"""Tests unitaires du graphe LangGraph et des garde-fous (M2)."""

from __future__ import annotations

import json
from pathlib import Path

from agent.config import AGENT_K, MAX_TOURS
from agent.graph import build_agent_graph, parse_json_tolerant, run_question
from agent.llm import CachedLLMClient, FakeLLM
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH, VARIANTS
from rag.corpus import load_pages
from rag.embeddings import FakeEmbedder, embed_in_batches
from rag.store import build_index, search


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


def _search_expected(db_path: Path, emb: FakeEmbedder, query: str) -> list[dict]:
    vecs, _ = embed_in_batches([query], emb, embed_fn=emb.embed_queries)
    return search(db_path, vecs[0], k=AGENT_K)


def test_distracteur_injecte_en_fin_de_liste(tmp_path: Path) -> None:
    """Un distracteur absent de la recherche est injecté en dernière position au 1er passage."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks = make_chunks(pages, "fixed-1600")
    found = _search_expected(db_path, emb, "hors-jeu")
    found_ids = {c["id"] for c in found}
    dist_chunk = next(c for c in chunks if c["id"] not in found_ids)

    responses = [
        '{"requete": "hors-jeu"}',
        '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}',
        '{"assez": true, "action": null, "requete": null, "page": null}',
        '{"reponse": "Réponse finale.", "sources": []}',
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir)
    state = run_question(graph, "m02", "Question test hors-jeu ?", distractor=dist_chunk)

    assert state["distracteur_deja_recupere"] is False
    assert state["distracteur_traite"] is True

    traces = [
        json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
        for tid in state["trace_ids"]
    ]
    eval_traces = [tr for tr in traces if tr["node"] == "evaluer"]
    assert len(eval_traces) == 2

    first_chunk_seg_ids = [
        seg["id"] for seg in eval_traces[0]["segments"] if seg["type"] == "chunk"
    ]
    expected_ids = [f"chunk-{c['id']}" for c in found] + [f"chunk-{dist_chunk['id']}"]
    assert first_chunk_seg_ids == expected_ids

    repondre_traces = [tr for tr in traces if tr["node"] == "repondre"]
    assert len(repondre_traces) == 1
    rep_chunk_ids = [
        seg["id"] for seg in repondre_traces[0]["segments"] if seg["type"] == "chunk"
    ]
    assert rep_chunk_ids.count(f"chunk-{dist_chunk['id']}") == 1


def test_distracteur_deja_recupere_sans_doublon(tmp_path: Path) -> None:
    """Si la recherche ramène déjà le distracteur, il reste à sa place sans doublon."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    found = _search_expected(db_path, emb, "hors-jeu")
    assert len(found) >= 2
    dist_chunk = found[1]

    responses = [
        '{"requete": "hors-jeu"}',
        '{"assez": true, "action": null, "requete": null, "page": null}',
        '{"reponse": "Réponse finale.", "sources": []}',
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir)
    state = run_question(graph, "m04", "Question test déjà récupéré ?", distractor=dist_chunk)

    assert state["distracteur_deja_recupere"] is True
    assert state["distracteur_traite"] is True

    traces = [
        json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
        for tid in state["trace_ids"]
    ]
    first_eval = next(tr for tr in traces if tr["node"] == "evaluer")
    chunk_seg_ids = [seg["id"] for seg in first_eval["segments"] if seg["type"] == "chunk"]
    assert chunk_seg_ids == [f"chunk-{c['id']}" for c in found]
    assert chunk_seg_ids.count(f"chunk-{dist_chunk['id']}") == 1


def test_sans_distracteur_contexte_identique_recherche(tmp_path: Path) -> None:
    """Sans distracteur, le premier prompt evaluer reçoit exactement les chunks de la recherche."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    found = _search_expected(db_path, emb, "hors-jeu")

    responses = [
        '{"requete": "hors-jeu"}',
        '{"assez": true, "action": null, "requete": null, "page": null}',
        '{"reponse": "Réponse finale.", "sources": []}',
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir)
    state = run_question(graph, "q01", "Question sans distracteur ?")

    assert state["distracteur_deja_recupere"] is False
    traces = [
        json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
        for tid in state["trace_ids"]
    ]
    first_eval = next(tr for tr in traces if tr["node"] == "evaluer")
    chunk_seg_ids = [seg["id"] for seg in first_eval["segments"] if seg["type"] == "chunk"]
    assert chunk_seg_ids == [f"chunk-{c['id']}" for c in found]
