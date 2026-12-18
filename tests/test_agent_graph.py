"""Tests unitaires du graphe LangGraph et des garde-fous (M2)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from agent.config import AGENT_K, MAX_TOURS, SEUIL_PERT_EVALUER
from agent.graph import (
    build_agent_graph,
    filtre_pertinence,
    parse_json_tolerant,
    run_question,
)
from agent.llm import CachedLLMClient, FakeLLM
from lab.ablation import (
    DEFAULT_EVALUER_CONTEXTS_PATH,
    DEFAULT_IMPORTANCE_PATH,
    DEFAULT_RELEVANCE_PATH,
    build_evaluer_variants,
    rebuild_segments,
)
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


def test_filtre_pertinence_regles() -> None:
    """Vérifie ordre conservé, distracteur gardé et exclu du max, ValueError et cas sans non-distracteur."""
    scores = {"c1": 0.80, "c2": 0.75, "c3": 0.60, "dist": 0.05}
    kept = filtre_pertinence(["c3", "dist", "c1", "c2"], scores, "dist", 0.08)
    assert kept == ["dist", "c1", "c2"]

    with pytest.raises(ValueError):
        filtre_pertinence(["c1", "inconnu"], {"c1": 0.80}, None, 0.08)

    only_dist = filtre_pertinence(["dist"], {"dist": 0.05}, "dist", 0.08)
    assert only_dist == ["dist"]


def test_filtre_pert08_reproduit_m5c() -> None:
    """Sur les 30 contextes evaluer de rang 1, filtre_pertinence reproduit ev-pert08-rep-1."""
    ev_ctx = json.loads(Path(DEFAULT_EVALUER_CONTEXTS_PATH).read_text(encoding="utf-8"))
    importance = json.loads(Path(DEFAULT_IMPORTANCE_PATH).read_text(encoding="utf-8"))
    relevance = json.loads(Path(DEFAULT_RELEVANCE_PATH).read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, str(ev_ctx["variant"]))}

    rang1 = [(k, v) for k, v in ev_ctx["questions"].items() if v["rang_evaluer"] == 1]
    assert len(rang1) == 30

    for key, ctx in rang1:
        qid = str(ctx["qid"])
        segs = rebuild_segments(ctx, chunks_by_id)
        chunk_ids = [str(s["source"]) for s in segs if s["type"] == "chunk"]
        imp_q = importance["questions"][qid]
        rel_q = relevance["questions"][qid]

        scores = {str(item["chunk_id"]): float(item["score_question"]) for item in rel_q["chunks"]}
        distractors = [str(c["chunk_id"]) for c in imp_q["chunks"] if c["distracteur"]]
        distractor_id = distractors[0] if distractors else None

        kept = filtre_pertinence(chunk_ids, scores, distractor_id, SEUIL_PERT_EVALUER)
        variants = build_evaluer_variants(key, segs, imp_q, rel_q)
        pert08 = next(v for v in variants if v["variante"] == "ev-pert08-rep-1")
        retired_seg_ids = set(pert08["retires"])
        expected_kept = [
            str(s["source"])
            for s in segs
            if s["type"] == "chunk" and str(s["id"]) not in retired_seg_ids
        ]
        assert kept == expected_kept, f"Écart pour {key} ({qid})"


def test_m5_saute_troisieme_evaluer(tmp_path: Path) -> None:
    """Avec evaluer-m5, le 3e evaluer est sauté et le prompt repondre reste identique."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)

    def _run_with_politique(politique: str, label: str) -> tuple[list[dict], str]:
        def responder(prompt: str) -> str:
            if "Tu dois formuler une requête de recherche" in prompt:
                return '{"requete": "hors-jeu"}'
            if "Tu dois évaluer si le contexte suffit" in prompt:
                return '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}'
            return '{"reponse": "Réponse finale.", "sources": []}'

        client = CachedLLMClient(
            cache_path=tmp_path / f"llm-{label}.json",
            max_calls=20,
            sleep=lambda _: None,
            fake_llm=FakeLLM(responder),
        )
        traces_dir = tmp_path / f"traces-{label}"
        graph = build_agent_graph(
            client, emb, db_path, pages_by_num, traces_dir, politique=politique
        )
        state = run_question(graph, "q_r1", "Question R1 ?")
        traces = [
            json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
            for tid in state["trace_ids"]
        ]
        rep_trace = next(tr for tr in traces if tr["node"] == "repondre")
        return traces, rep_trace["prompt"]

    traces_aucune, prompt_rep_aucune = _run_with_politique("aucune", "aucune")
    traces_m5, prompt_rep_m5 = _run_with_politique("evaluer-m5", "m5")

    eval_aucune = [tr for tr in traces_aucune if tr["node"] == "evaluer"]
    eval_m5 = [tr for tr in traces_m5 if tr["node"] == "evaluer"]
    assert len(eval_aucune) == 3
    assert len(eval_m5) == 2
    assert prompt_rep_m5 == prompt_rep_aucune


def test_m5_filtre_seulement_premier_evaluer(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Avec evaluer-m5, seul le 1er evaluer est filtré ; le 2e et repondre voient tous les chunks."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks = make_chunks(pages, "fixed-1600")
    found = _search_expected(db_path, emb, "hors-jeu")
    assert len(found) == AGENT_K
    found_ids = {c["id"] for c in found}
    dist_chunk = next(c for c in chunks if c["id"] not in found_ids)

    kept_non_dist = {found[0]["id"], found[2]["id"]}

    def fake_scores_question(question: str, chunk_list: list[dict], embedder, vector_cache=None) -> dict[str, float]:
        out: dict[str, float] = {}
        for c in chunk_list:
            cid = str(c["id"])
            if cid == dist_chunk["id"]:
                out[cid] = 0.05
            elif cid in kept_non_dist:
                out[cid] = 0.80
            else:
                out[cid] = 0.50
        return out

    monkeypatch.setattr("agent.graph.scores_question", fake_scores_question)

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
    graph = build_agent_graph(
        client, emb, db_path, pages_by_num, traces_dir, politique="evaluer-m5"
    )
    state = run_question(graph, "m_r2", "Question R2 ?", distractor=dist_chunk)

    traces = [
        json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
        for tid in state["trace_ids"]
    ]
    eval_traces = [tr for tr in traces if tr["node"] == "evaluer"]
    rep_trace = next(tr for tr in traces if tr["node"] == "repondre")
    assert len(eval_traces) == 2

    eval1_ids = [seg["source"] for seg in eval_traces[0]["segments"] if seg["type"] == "chunk"]
    eval2_ids = [seg["source"] for seg in eval_traces[1]["segments"] if seg["type"] == "chunk"]
    rep_ids = [seg["source"] for seg in rep_trace["segments"] if seg["type"] == "chunk"]
    all_state_ids = [str(c["id"]) for c in state["chunks"]]

    expected_eval1 = [str(c["id"]) for c in found if c["id"] in kept_non_dist] + [str(dist_chunk["id"])]
    assert eval1_ids == expected_eval1
    assert eval2_ids == all_state_ids
    assert rep_ids == all_state_ids
    assert len(all_state_ids) >= len(found) + 1


def test_politique_inconnue_refusee(tmp_path: Path) -> None:
    """build_agent_graph lève ValueError si politique est inconnue."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=5,
        sleep=lambda _: None,
        fake_llm=FakeLLM(["{}"]),
    )
    with pytest.raises(ValueError, match="politique-inconnue"):
        build_agent_graph(
            client, emb, db_path, pages_by_num, tmp_path / "traces", politique="politique-inconnue"
        )


FIXTURE_PROMPTS_PATH = Path("tests/fixtures/prompts-politiques-m5e.json")


def _prompts_scenarios(tmp_path: Path, politique: str) -> list[str]:
    """Exécute les 3 scénarios de référence sous une politique et renvoie les prompts tracés."""
    work_dir = tmp_path / politique
    work_dir.mkdir(parents=True, exist_ok=True)
    db_path, pages_by_num, emb = _build_test_index(work_dir)
    first_page = min(pages_by_num)

    def responder(prompt: str) -> str:
        if "Tu dois formuler une requête de recherche" in prompt:
            return '{"requete": "hors-jeu"}'
        if "Tu dois évaluer si le contexte suffit" in prompt:
            if "Question : Scénario A ?" in prompt:
                return '{"assez": true, "action": null, "requete": null, "page": null}'
            if "Question : Scénario B ?" in prompt:
                return '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}'
            if f"outil: lire_page({first_page})" in prompt:
                return '{"assez": true, "action": null, "requete": null, "page": null}'
            return json.dumps(
                {"assez": False, "action": "lire_page", "requete": None, "page": first_page}
            )
        return '{"reponse": "Réponse finale.", "sources": []}'

    client = CachedLLMClient(
        cache_path=work_dir / "llm.json",
        max_calls=30,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responder),
    )
    traces_dir = work_dir / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir, politique=politique)

    scenarios = [
        ("s_a", "Scénario A ?"),
        ("s_b", "Scénario B ?"),
        ("s_c", "Scénario C ?"),
    ]
    prompts: list[str] = []
    for qid, question in scenarios:
        state = run_question(graph, qid, question)
        for tid in state["trace_ids"]:
            tr = json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8"))
            prompts.append(str(tr["prompt"]))
    return prompts


def test_aucune_prompts_inchanges(tmp_path: Path) -> None:
    """H3 : les prompts sous aucune et evaluer-m5 sont identiques à la fixture pré-M5e."""
    expected = json.loads(FIXTURE_PROMPTS_PATH.read_text(encoding="utf-8"))
    for politique in ("aucune", "evaluer-m5"):
        actual_hashes = [
            hashlib.sha256(p.encode("utf-8")).hexdigest()
            for p in _prompts_scenarios(tmp_path, politique)
        ]
        assert actual_hashes == expected[politique]


PROMPT_EVALUER_FUSION_EXACT = (
    "Tu dois évaluer si le contexte suffit pour répondre à la question. "
    "S'il suffit, réponds à la question en t'appuyant uniquement sur le contexte fourni. "
    'Réponds en JSON : {"assez": true, "reponse": "...", "sources": ["id_chunk", ...]} '
    'si le contexte suffit, sinon {"assez": false, "action": "lire_page"|"chercher", '
    '"requete": string|null, "page": int|null}.\n\n'
)


def _load_traces(traces_dir: Path, trace_ids: list[str]) -> list[dict]:
    return [json.loads((traces_dir / f"{tid}.json").read_text(encoding="utf-8")) for tid in trace_ids]


def test_fusion_repond_des_premier_evaluer(tmp_path: Path) -> None:
    """Scénario (a) sous fusion : 2 appels (planifier + evaluer), aucun repondre, repondu=True."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    responses = [
        '{"requete": "hors-jeu"}',
        json.dumps({"assez": True, "reponse": "Réponse directe fusionnée.", "sources": []}),
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir, politique="fusion")
    state = run_question(graph, "f_a", "Question fusion directe ?")

    traces = _load_traces(traces_dir, state["trace_ids"])
    assert [tr["node"] for tr in traces] == ["planifier", "evaluer"]
    assert state["reponse"] == "Réponse directe fusionnée."
    assert state["repondu"] is True


def test_fusion_cherche_puis_repond(tmp_path: Path) -> None:
    """Sous fusion : chercher puis assez=true -> 3 appels (planifier, evaluer x2), aucun repondre."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    responses = [
        '{"requete": "hors-jeu"}',
        json.dumps({"assez": False, "action": "chercher", "requete": "penalty surface", "page": None}),
        json.dumps({"assez": True, "reponse": "Réponse après recherche.", "sources": []}),
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir, politique="fusion")
    state = run_question(graph, "f_b1", "Question fusion cherche ?")

    traces = _load_traces(traces_dir, state["trace_ids"])
    assert [tr["node"] for tr in traces] == ["planifier", "evaluer", "evaluer"]
    assert state["reponse"] == "Réponse après recherche."
    assert state["repondu"] is True


def test_fusion_tours_max_repondre(tmp_path: Path) -> None:
    """H4 : scénario (b) sous fusion -> 4 appels exacts et prompt repondre identique à aucune."""

    def _run_scenario_b(politique: str) -> tuple[list[dict], str]:
        work_dir = tmp_path / politique
        work_dir.mkdir(parents=True, exist_ok=True)
        db_path, pages_by_num, emb = _build_test_index(work_dir)

        def responder(prompt: str) -> str:
            if "Tu dois formuler une requête de recherche" in prompt:
                return '{"requete": "hors-jeu"}'
            if "Tu dois évaluer si le contexte suffit" in prompt:
                return '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}'
            return '{"reponse": "Réponse finale.", "sources": []}'

        client = CachedLLMClient(
            cache_path=work_dir / "llm.json",
            max_calls=20,
            sleep=lambda _: None,
            fake_llm=FakeLLM(responder),
        )
        traces_dir = work_dir / "traces"
        graph = build_agent_graph(
            client, emb, db_path, pages_by_num, traces_dir, politique=politique
        )
        state = run_question(graph, "q_max", "Question tours max ?")
        traces = _load_traces(traces_dir, state["trace_ids"])
        rep_trace = next(tr for tr in traces if tr["node"] == "repondre")
        return traces, str(rep_trace["prompt"])

    traces_aucune, prompt_rep_aucune = _run_scenario_b("aucune")
    traces_fusion, prompt_rep_fusion = _run_scenario_b("fusion")

    assert [tr["node"] for tr in traces_fusion] == ["planifier", "evaluer", "evaluer", "repondre"]
    assert len(traces_aucune) == 5
    assert prompt_rep_fusion == prompt_rep_aucune


def test_fusion_repli_vers_repondre(tmp_path: Path) -> None:
    """Sous fusion : assez=true sans réponse ou JSON illisible 2 fois -> repli vers repondre."""

    def _run_case(name: str, qid: str, question: str, responses: list[str], politique: str) -> tuple[dict, list[dict]]:
        sub = tmp_path / f"{name}_{politique}"
        sub.mkdir(parents=True, exist_ok=True)
        db, pages, emb = _build_test_index(sub)
        client = CachedLLMClient(
            cache_path=sub / "llm.json",
            max_calls=20,
            sleep=lambda _: None,
            fake_llm=FakeLLM(responses),
        )
        traces_dir = sub / "traces"
        graph = build_agent_graph(client, emb, db, pages, traces_dir, politique=politique)
        state = run_question(graph, qid, question)
        return state, _load_traces(traces_dir, state["trace_ids"])

    # Sous-cas 1 : {"assez": true} sans réponse
    responses1 = [
        '{"requete": "hors-jeu"}',
        '{"assez": true}',
        '{"reponse": "Réponse de repli 1.", "sources": []}',
    ]
    state1, traces1 = _run_case("sans_reponse", "f_rep1", "Question sans réponse ?", responses1, "fusion")
    _, traces_ref1 = _run_case("sans_reponse", "f_rep1", "Question sans réponse ?", responses1, "aucune")
    assert [tr["node"] for tr in traces1] == ["planifier", "evaluer", "repondre"]
    assert "repli_fusion" not in state1["history"]
    assert traces1[1].get("repli_fusion") is True
    assert traces1[-1]["prompt"] == traces_ref1[-1]["prompt"]
    assert state1["repondu"] is False
    assert state1["reponse"] == "Réponse de repli 1."

    # Sous-cas 2 : texte illisible deux fois dans evaluer
    responses2 = [
        '{"requete": "hors-jeu"}',
        "texte non json 1",
        "texte non json 2",
        '{"reponse": "Réponse de repli 2.", "sources": []}',
    ]
    state2, traces2 = _run_case("illisible", "f_rep2", "Question JSON illisible ?", responses2, "fusion")
    _, traces_ref2 = _run_case("illisible", "f_rep2", "Question JSON illisible ?", responses2, "aucune")
    assert [tr["node"] for tr in traces2] == ["planifier", "evaluer", "evaluer", "repondre"]
    assert traces2[1]["parse_error"] is True
    assert traces2[2]["parse_error"] is True
    assert "repli_fusion" not in state2["history"]
    assert traces2[2].get("repli_fusion") is True
    assert traces2[-1]["prompt"] == traces_ref2[-1]["prompt"]
    assert state2["repondu"] is False
    assert state2["reponse"] == "Réponse de repli 2."


def test_fusion_sources_invalides_retirees(tmp_path: Path) -> None:
    """Sous fusion : sources invalides retirées et consignées dans la dernière trace evaluer."""
    db_path, pages_by_num, emb = _build_test_index(tmp_path)
    found = _search_expected(db_path, emb, "hors-jeu")
    real_id = str(found[0]["id"])

    responses = [
        '{"requete": "hors-jeu"}',
        json.dumps(
            {
                "assez": True,
                "reponse": "Réponse avec source invalide.",
                "sources": [real_id, "inconnu-9999"],
            }
        ),
    ]
    client = CachedLLMClient(
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = tmp_path / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir, politique="fusion")
    state = run_question(graph, "f_src", "Question sources ?")

    traces = _load_traces(traces_dir, state["trace_ids"])
    eval_traces = [tr for tr in traces if tr["node"] == "evaluer"]
    assert len(eval_traces) == 1
    assert state["sources"] == [real_id]
    assert state["repondu"] is True
    assert eval_traces[-1]["sources_invalides"] == ["inconnu-9999"]


def test_fusion_prompt_systeme_exact(tmp_path: Path) -> None:
    """Sous fusion : 1er segment sys-eval-fusion exact et reste identique à aucune."""

    def _first_eval_segments(politique: str) -> list[dict]:
        work_dir = tmp_path / politique
        work_dir.mkdir(parents=True, exist_ok=True)
        db_path, pages_by_num, emb = _build_test_index(work_dir)
        responses = [
            '{"requete": "hors-jeu"}',
            '{"assez": true, "reponse": "OK.", "sources": []}',
            '{"reponse": "OK.", "sources": []}',
        ]
        client = CachedLLMClient(
            cache_path=work_dir / "llm.json",
            max_calls=20,
            sleep=lambda _: None,
            fake_llm=FakeLLM(responses),
        )
        traces_dir = work_dir / "traces"
        graph = build_agent_graph(
            client, emb, db_path, pages_by_num, traces_dir, politique=politique
        )
        state = run_question(graph, "f_seg", "Question segments ?")
        traces = _load_traces(traces_dir, state["trace_ids"])
        eval_trace = next(tr for tr in traces if tr["node"] == "evaluer")
        return eval_trace["segments"]

    segs_aucune = _first_eval_segments("aucune")
    segs_fusion = _first_eval_segments("fusion")

    assert segs_fusion[0]["id"] == "sys-eval-fusion"
    assert segs_fusion[0]["type"] == "system"
    assert segs_fusion[0]["source"] == "prompt_evaluer_fusion"
    assert segs_fusion[0]["text"] == PROMPT_EVALUER_FUSION_EXACT
    assert segs_fusion[1:] == segs_aucune[1:]


def _run_politique_case(
    tmp_path: Path,
    name: str,
    politique: str,
    qid: str,
    question: str,
    responses: list[str],
) -> tuple[dict, list[dict]]:
    """Exécute une question avec FakeLLM sous une politique et retourne état et traces.

    Entrée : tmp_path (Path) ; name (str, sous-dossier) ; politique (str) ;
    qid (str) ; question (str) ; responses (list[str] pour FakeLLM).
    Comment : construit un index de test isolé, compile le graphe avec politique,
    exécute run_question puis charge toutes les traces dans l'ordre d'appel.
    Sortie : tuple (état final du graphe, liste des dicts de traces).
    """
    sub = tmp_path / f"{name}_{politique}"
    sub.mkdir(parents=True, exist_ok=True)
    db_path, pages_by_num, emb = _build_test_index(sub)
    client = CachedLLMClient(
        cache_path=sub / "llm.json",
        max_calls=20,
        sleep=lambda _: None,
        fake_llm=FakeLLM(responses),
    )
    traces_dir = sub / "traces"
    graph = build_agent_graph(client, emb, db_path, pages_by_num, traces_dir, politique=politique)
    state = run_question(graph, qid, question)
    return state, _load_traces(traces_dir, state["trace_ids"])


def test_fusion2_premier_evaluer_identique_aucune(tmp_path: Path) -> None:
    """H3 : sous fusion-2, le 1er prompt evaluer et son segment sys-eval égalent aucune."""
    responses = [
        '{"requete": "hors-jeu"}',
        '{"assez": true, "action": null, "requete": null, "page": null}',
        '{"reponse": "OK.", "sources": []}',
    ]
    _, traces_aucune = _run_politique_case(
        tmp_path, "premier_eval", "aucune", "f2_p1", "Question 1er evaluer ?", responses
    )
    _, traces_f2 = _run_politique_case(
        tmp_path, "premier_eval", "fusion-2", "f2_p1", "Question 1er evaluer ?", responses
    )
    eval_aucune = next(tr for tr in traces_aucune if tr["node"] == "evaluer")
    eval_f2 = next(tr for tr in traces_f2 if tr["node"] == "evaluer")

    assert eval_f2["prompt"] == eval_aucune["prompt"]
    assert eval_f2["segments"][0]["id"] == "sys-eval"


def test_fusion2_chemins(tmp_path: Path) -> None:
    """H5 : les 3 chemins sous fusion-2 (assez au 1er, fusion au 2e, chercher aux 2)."""
    # Sous-cas (a) : assez: true au 1er evaluer -> planifier, evaluer, repondre (3 appels)
    responses_a = [
        '{"requete": "hors-jeu"}',
        '{"assez": true, "action": null, "requete": null, "page": null}',
        '{"reponse": "Réponse cas A.", "sources": []}',
    ]
    _, traces_a_ref = _run_politique_case(
        tmp_path, "cas_a", "aucune", "f2_a", "Question cas A ?", responses_a
    )
    state_a, traces_a = _run_politique_case(
        tmp_path, "cas_a", "fusion-2", "f2_a", "Question cas A ?", responses_a
    )
    assert [tr["node"] for tr in traces_a] == ["planifier", "evaluer", "repondre"]
    assert traces_a[-1]["prompt"] == traces_a_ref[-1]["prompt"]
    assert state_a["reponse"] == "Réponse cas A."

    # Sous-cas (b) : chercher, puis réponse fusionnée au 2e evaluer -> 3 appels, repondu=True
    responses_b = [
        '{"requete": "hors-jeu"}',
        '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}',
        json.dumps({"assez": True, "reponse": "Réponse cas B.", "sources": []}),
    ]
    state_b, traces_b = _run_politique_case(
        tmp_path, "cas_b", "fusion-2", "f2_b", "Question cas B ?", responses_b
    )
    assert [tr["node"] for tr in traces_b] == ["planifier", "evaluer", "evaluer"]
    assert traces_b[1]["segments"][0]["id"] == "sys-eval"
    assert traces_b[2]["segments"][0]["id"] == "sys-eval-fusion"
    assert state_b["repondu"] is True
    assert state_b["reponse"] == "Réponse cas B."

    # Sous-cas (c) : chercher aux 2 evaluer -> planifier, evaluer, evaluer, repondre (4 appels)
    responses_c = [
        '{"requete": "hors-jeu"}',
        '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}',
        '{"assez": false, "action": "chercher", "requete": "surface réparation", "page": null}',
        '{"reponse": "Réponse cas C.", "sources": []}',
    ]
    state_c, traces_c = _run_politique_case(
        tmp_path, "cas_c", "fusion-2", "f2_c", "Question cas C ?", responses_c
    )
    assert [tr["node"] for tr in traces_c] == ["planifier", "evaluer", "evaluer", "repondre"]
    assert state_c["tours"] == MAX_TOURS
    assert state_c["reponse"] == "Réponse cas C."


def test_fusion2_repli_vers_repondre(tmp_path: Path) -> None:
    """Sous fusion-2 : au 2e evaluer, assez=true sans réponse -> repli vers repondre."""
    responses = [
        '{"requete": "hors-jeu"}',
        '{"assez": false, "action": "chercher", "requete": "penalty surface", "page": null}',
        '{"assez": true}',
        '{"reponse": "Réponse de repli fusion-2.", "sources": []}',
    ]
    state, traces = _run_politique_case(
        tmp_path, "repli", "fusion-2", "f2_rep", "Question repli fusion-2 ?", responses
    )
    assert [tr["node"] for tr in traces] == ["planifier", "evaluer", "evaluer", "repondre"]
    assert traces[1].get("repli_fusion") is None
    assert traces[2].get("repli_fusion") is True
    assert "repli_fusion" not in state["history"]
    assert state["repondu"] is False
    assert state["reponse"] == "Réponse de repli fusion-2."
