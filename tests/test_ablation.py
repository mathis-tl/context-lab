"""Tests unitaires du moteur d'ablation de l'étape repondre (M4a, sans réseau)."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from agent.config import AGENT_LLM
from agent.graph import chunk_segment
from agent.llm import (
    FATAL_HTTP_CODES,
    CachedLLMClient,
    FakeLLM,
    LLMCallError,
    build_llm_params,
    compute_llm_cache_key,
)
from agent.trace import assemble_prompt, make_segment
from lab.ablation import (
    DEFAULT_EVALUER_CONTEXTS_PATH,
    DEFAULT_IMPORTANCE_PATH,
    DEFAULT_RELEVANCE_PATH,
    NIVEAUX_M4,
    NIVEAUX_ORDRE,
    SEUILS_PERTINENCE,
    build_evaluer_variants,
    build_policy_variants,
    build_relevance_variants,
    build_variants,
    freeze_contexts,
    rebuild_segments,
    run_ablation,
)
from lab.ablation import (
    main as ablation_main,
)
from lab.quota_probe import Reponse
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages


class FakeClock:
    """Horloge déterministe pour tester les pauses et échéances sans attendre."""

    def __init__(self, start: float = 100.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _gemini_ok_body(text: str) -> str:
    return json.dumps(
        {
            "candidates": [{"content": {"parts": [{"text": text}]}}],
            "usageMetadata": {
                "promptTokenCount": 50,
                "candidatesTokenCount": 15,
                "totalTokenCount": 65,
            },
        }
    )


def _sample_chunks(n: int = 2) -> list[dict]:
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    return make_chunks(pages, "fixed-1600")[:n]


def _write_synthetic_fixture(tmp_path: Path, n_questions: int = 2) -> tuple[Path, Path]:
    chunks = _sample_chunks(2)
    questions = []
    frozen_questions = {}

    for idx in range(1, n_questions + 1):
        qid = f"q{idx:02d}"
        q_text = f"Question synthétique {idx} ?"
        questions.append(
            {
                "id": qid,
                "question": q_text,
                "type": "single",
                "needs": [],
                "answer": f"Réponse {idx}.",
            }
        )
        segs = [
            make_segment("sys-rep", "system", "prompt_repondre", "System prompt\n\n"),
            make_segment("q-1", "question", qid, f"Question : {q_text}\n\n"),
            chunk_segment(chunks[0]),
            chunk_segment(chunks[1]),
            make_segment(
                "history-1",
                "history",
                "agent_history",
                f"Historique des recherches :\nplanifier: req {idx}\n\n",
            ),
        ]
        full_prompt, _ = assemble_prompt(segs)
        frozen_segs = []
        for s in segs:
            item = {"id": s["id"], "type": s["type"], "source": s["source"]}
            if s["type"] != "chunk":
                item["text"] = s["text"]
            frozen_segs.append(item)
        frozen_questions[qid] = {
            "segments": frozen_segs,
            "prompt_sha256": hashlib.sha256(full_prompt.encode("utf-8")).hexdigest(),
        }

    questions_path = tmp_path / "questions.json"
    contexts_path = tmp_path / "contexts.json"
    questions_path.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    contexts_path.write_text(
        json.dumps(
            {"variant": "fixed-1600", "run": "test", "questions": frozen_questions},
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return contexts_path, questions_path


def test_build_llm_params_repetition_absente_ou_zero_inchangee() -> None:
    """H4 : repetition absent ou <= 0 laisse build_llm_params strictement inchangé."""
    base = build_llm_params(AGENT_LLM)
    assert "repetition" not in base
    assert build_llm_params({**AGENT_LLM, "repetition": 0}) == base
    assert build_llm_params({**AGENT_LLM, "repetition": -1}) == base

    rep1 = build_llm_params({**AGENT_LLM, "repetition": 1})
    rep2 = build_llm_params({**AGENT_LLM, "repetition": 2})
    assert rep1 == {**base, "repetition": 1}
    assert rep2 == {**base, "repetition": 2}


def test_repetition_change_cle_pas_le_payload(tmp_path: Path) -> None:
    """H4 : repetition change l'empreinte de cache mais n'est jamais envoyée dans le payload HTTP."""
    captured_payloads: list[dict] = []

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        assert body is not None
        captured_payloads.append(json.loads(body.decode("utf-8")))
        return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))

    prompt = "Prompt identique pour vérifier la clé."
    k0 = compute_llm_cache_key(
        AGENT_LLM["provider"], AGENT_LLM["model"], build_llm_params(AGENT_LLM), prompt
    )
    k1 = compute_llm_cache_key(
        AGENT_LLM["provider"],
        AGENT_LLM["model"],
        build_llm_params({**AGENT_LLM, "repetition": 1}),
        prompt,
    )
    k2 = compute_llm_cache_key(
        AGENT_LLM["provider"],
        AGENT_LLM["model"],
        build_llm_params({**AGENT_LLM, "repetition": 2}),
        prompt,
    )
    assert len({k0, k1, k2}) == 3

    cache_path = tmp_path / "cache.json"
    clk = FakeClock()
    for cfg in (
        AGENT_LLM,
        {**AGENT_LLM, "repetition": 1},
        {**AGENT_LLM, "repetition": 2},
    ):
        client = CachedLLMClient(
            config=cfg,
            cache_path=cache_path,
            max_calls=10,
            clock=clk,
            sleep=clk.sleep,
            send=fake_send,
            env={"GEMINI_API_KEY": "fake-key"},
        )
        res = client.generate(prompt)
        assert not res.from_cache

    assert len(captured_payloads) == 3
    for payload in captured_payloads:
        assert "repetition" not in json.dumps(payload)
    assert captured_payloads[0] == captured_payloads[1] == captured_payloads[2]


def test_contexts_m3_reconstruits_sha256() -> None:
    """H1 & H5 : les 30 contextes figés se reconstruisent caractère pour caractère."""
    contexts_path = Path("data/eval/m3-repondre-contexts.json")
    assert contexts_path.exists()
    data = json.loads(contexts_path.read_text(encoding="utf-8"))
    questions = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert len(questions) == 30
    assert list(data["questions"].keys()) == [q["id"] for q in questions]

    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, data["variant"])}

    for q in questions:
        qid = q["id"]
        entry = data["questions"][qid]
        for seg in entry["segments"]:
            if seg["type"] == "chunk":
                assert "text" not in seg
            else:
                assert "text" in seg
        rebuilt = rebuild_segments(entry, chunks_by_id)
        prompt, _ = assemble_prompt(rebuilt)
        sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        assert sha == entry["prompt_sha256"]


def test_freeze_refuse_trace_repondre_manquante_ou_double(tmp_path: Path) -> None:
    """H2 : freeze_contexts lève ValueError citant le qid si 0 ou >= 2 traces repondre."""
    q_path = tmp_path / "questions.json"
    q_path.write_text(
        json.dumps(
            [{"id": "q01", "question": "Q1"}, {"id": "q02", "question": "Q2"}],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    def write_tr(d: Path, name: str, qid: str, node: str, prompt: str) -> None:
        d.mkdir(parents=True, exist_ok=True)
        seg = make_segment("s1", "system", "sys", prompt)
        (d / name).write_text(
            json.dumps({"qid": qid, "node": node, "prompt": prompt, "segments": [seg]}),
            encoding="utf-8",
        )

    # Cas 1 : trace repondre manquante pour q02
    tr1 = tmp_path / "tr_missing"
    write_tr(tr1, "q01-1.json", "q01", "repondre", "Prompt 1")
    write_tr(tr1, "q02-1.json", "q02", "planifier", "Plan 2")
    with pytest.raises(ValueError, match="q02"):
        freeze_contexts(tr1, q_path)

    # Cas 2 : double trace repondre pour q01
    tr2 = tmp_path / "tr_double"
    write_tr(tr2, "q01-1.json", "q01", "repondre", "Prompt 1a")
    write_tr(tr2, "q01-2.json", "q01", "repondre", "Prompt 1b")
    write_tr(tr2, "q02-1.json", "q02", "repondre", "Prompt 2")
    with pytest.raises(ValueError, match="q01"):
        freeze_contexts(tr2, q_path)

    # Cas 3 : CLI freeze refuse d'écraser un fichier existant (code 1)
    tr3 = tmp_path / "tr_ok"
    write_tr(tr3, "q01-1.json", "q01", "repondre", "Prompt 1")
    write_tr(tr3, "q02-1.json", "q02", "repondre", "Prompt 2")
    out_file = tmp_path / "out.json"
    out_file.write_text("existant", encoding="utf-8")
    rc = ablation_main(
        ["freeze", "--traces", str(tr3), "--questions", str(q_path), "--out", str(out_file)]
    )
    assert rc == 1
    assert out_file.read_text(encoding="utf-8") == "existant"


def test_build_variants_total_m3_345() -> None:
    """H3 : les 30 contextes M3 produisent exactement 345 variantes (60 bruit, 60 groupe, 225 chunk)."""
    data = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, data["variant"])}

    all_variants: list[dict] = []
    for qid, entry in data["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        variants = build_variants(qid, segs)
        assert variants[0]["variante"] == "rep-1"
        assert variants[1]["variante"] == "rep-2"
        assert variants[2]["variante"] == "sans-chunks"
        assert variants[3]["variante"] == "sans-historique"
        all_variants.extend(variants)

    assert len(all_variants) == 345
    assert sum(1 for v in all_variants if v["niveau"] == "bruit") == 60
    assert sum(1 for v in all_variants if v["niveau"] == "groupe") == 60
    assert sum(1 for v in all_variants if v["niveau"] == "chunk") == 225


def test_variante_sans_chunk_retire_un_seul_segment() -> None:
    """Sur toutes les variantes chunk des 30 questions, seul le texte du chunk ciblé disparaît."""
    data = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, data["variant"])}

    checked = 0
    for qid, entry in data["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        full_prompt, _ = assemble_prompt(segs)
        segs_by_id = {s["id"]: s for s in segs}
        for v in build_variants(qid, segs):
            if v["niveau"] != "chunk":
                continue
            checked += 1
            assert len(v["retires"]) == 1
            seg_id = v["retires"][0]
            seg = segs_by_id[seg_id]
            assert v["variante"] == f"sans-chunk-{seg['source']}"
            assert v["prompt"] == full_prompt.replace(seg["text"], "", 1)
            assert len(v["prompt"]) == len(full_prompt) - len(seg["text"])
    assert checked == 225


def test_run_ablation_ordre_des_niveaux(tmp_path: Path) -> None:
    """run_ablation exécute bruit puis groupe puis chunk, puis par qid, et gère le parse JSON."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=2)
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "cache.json"
    clk = FakeClock()

    call_idx = 0

    def responder(prompt: str) -> str:
        nonlocal call_idx
        call_idx += 1
        if call_idx == 2:
            return "Texte non JSON pour tester parse_error."
        return '{"reponse": "Réponse valide.", "sources": ["fixed-1600-0001"]}'

    fake = FakeLLM(responder)
    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=cache_path,
        max_calls=20,
        deadline_seconds=780.0,
        niveaux=("bruit", "groupe", "chunk"),
        llm=fake,
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc == 0
    # 2 questions * (2 bruit + 2 groupe + 2 chunk) = 12 variantes, 1 seul appel chacune
    assert fake.call_count == 12

    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 12
    assert [(r["niveau"], r["qid"], r["variante"]) for r in rows] == [
        ("bruit", "q01", "rep-1"),
        ("bruit", "q01", "rep-2"),
        ("bruit", "q02", "rep-1"),
        ("bruit", "q02", "rep-2"),
        ("groupe", "q01", "sans-chunks"),
        ("groupe", "q01", "sans-historique"),
        ("groupe", "q02", "sans-chunks"),
        ("groupe", "q02", "sans-historique"),
        ("chunk", "q01", f"sans-chunk-{rows[8]['retires'][0].removeprefix('chunk-')}"),
        ("chunk", "q01", f"sans-chunk-{rows[9]['retires'][0].removeprefix('chunk-')}"),
        ("chunk", "q02", f"sans-chunk-{rows[10]['retires'][0].removeprefix('chunk-')}"),
        ("chunk", "q02", f"sans-chunk-{rows[11]['retires'][0].removeprefix('chunk-')}"),
    ]
    assert rows[1]["parse_error"] is True
    assert rows[1]["reponse"] == "Texte non JSON pour tester parse_error."
    assert rows[1]["sources"] == []
    assert rows[0]["parse_error"] is False
    assert rows[0]["reponse"] == "Réponse valide."
    assert rows[0]["sources"] == ["fixed-1600-0001"]

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["calls_made"] == 12
    assert summary["cache_hits"] == 0
    assert summary["variantes_total"] == 12
    assert summary["variantes_faites"] == 12
    assert summary["variantes_restantes"] == 0
    assert summary["par_niveau"]["bruit"]["faites"] == 4
    assert summary["par_niveau"]["groupe"]["faites"] == 4
    assert summary["par_niveau"]["chunk"]["faites"] == 4
    assert summary["tokens"]["total"] > 0


def test_run_ablation_budget_refuse_code_2_zero_appel(tmp_path: Path) -> None:
    """Budget refusé si variantes absentes du cache > max_calls : code 2 et 0 appel."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=2)
    out_dir = tmp_path / "out"
    fake = FakeLLM(['{"reponse": "ok", "sources": []}'])

    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        max_calls=5,
        deadline_seconds=780.0,
        llm=fake,
        sleep=lambda _: None,
    )
    assert rc == 2
    assert fake.call_count == 0
    assert not (out_dir / "ablation-answers.jsonl").exists()


def test_run_ablation_relance_zero_appel(tmp_path: Path) -> None:
    """Une relance avec le même cache sert toutes les variantes avec 0 appel réel."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=2)
    cache_path = tmp_path / "cache.json"
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    clk = FakeClock()

    fake1 = FakeLLM(['{"reponse": "ok", "sources": []}'])
    rc1 = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out1,
        cache_path=cache_path,
        max_calls=20,
        deadline_seconds=780.0,
        llm=fake1,
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc1 == 0
    assert fake1.call_count == 12

    fake2 = FakeLLM(['{"reponse": "ne doit pas être appelé", "sources": []}'])
    rc2 = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out2,
        cache_path=cache_path,
        max_calls=20,
        deadline_seconds=780.0,
        llm=fake2,
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc2 == 0
    assert fake2.call_count == 0
    summary2 = json.loads((out2 / "summary.json").read_text(encoding="utf-8"))
    assert summary2["calls_made"] == 0
    assert summary2["cache_hits"] == 12
    assert summary2["variantes_faites"] == 12
    assert summary2["variantes_restantes"] == 0
    rows2 = [
        json.loads(line)
        for line in (out2 / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows2) == 12
    assert all(r["from_cache"] is True for r in rows2)


def test_run_ablation_max_calls_partiel_code_3(tmp_path: Path) -> None:
    """Atteinte du plafond max_calls en cours de run : code 3, résultats partiels et summary."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    out_dir = tmp_path / "out"
    clk = FakeClock()
    attempts = 0

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return Reponse(503, {}, '{"error": {"status": "UNAVAILABLE"}}')
        return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))

    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        max_calls=4,
        deadline_seconds=780.0,
        niveaux=("bruit", "groupe"),
        send=mock_send,
        env={"GEMINI_API_KEY": "fake-key"},
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc == 3
    assert attempts == 4
    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 3
    assert [r["variante"] for r in rows] == ["rep-1", "rep-2", "sans-chunks"]

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["calls_made"] == 4
    assert summary["variantes_total"] == 4
    assert summary["variantes_faites"] == 3
    assert summary["variantes_restantes"] == 1
    assert summary["par_niveau"]["bruit"]["faites"] == 2
    assert summary["par_niveau"]["groupe"]["faites"] == 1
    assert summary["par_niveau"]["groupe"]["restantes"] == 1


def test_run_ablation_sha_faux_refuse_avant_appel(tmp_path: Path) -> None:
    """Un prompt_sha256 faux lève ValueError avant tout appel LLM."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    data = json.loads(contexts_path.read_text(encoding="utf-8"))
    data["questions"]["q01"]["prompt_sha256"] = "0" * 64
    contexts_path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")

    out_dir = tmp_path / "out"
    fake = FakeLLM(['{"reponse": "ok", "sources": []}'])
    with pytest.raises(ValueError, match="q01"):
        run_ablation(
            contexts_path=contexts_path,
            questions_path=questions_path,
            out_dir=out_dir,
            cache_path=tmp_path / "cache.json",
            max_calls=20,
            deadline_seconds=780.0,
            llm=fake,
            sleep=lambda _: None,
        )
    assert fake.call_count == 0
    assert not (out_dir / "ablation-answers.jsonl").exists()


def test_policy_variants_counts() -> None:
    """H3 : 180 variantes politique sur M3 (60/politique), 13 top-5 et 1 oracle identiques au complet, 6 oracles vides."""
    assert "politique" in NIVEAUX_ORDRE
    assert "politique" not in NIVEAUX_M4
    contexts = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    importance = json.loads(DEFAULT_IMPORTANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    all_variants: list[dict] = []
    identical_to_full = {"top-3": 0, "top-5": 0, "oracle": 0}
    oracle_no_chunks = 0

    for qid, entry in contexts["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        full_prompt, _ = assemble_prompt(segs)
        total_chunks = sum(1 for s in segs if s["type"] == "chunk")
        variants = build_policy_variants(qid, segs, importance["questions"][qid])
        assert [v["variante"] for v in variants] == [
            "top-3-rep-1",
            "top-3-rep-2",
            "top-5-rep-1",
            "top-5-rep-2",
            "oracle-rep-1",
            "oracle-rep-2",
        ]
        assert all(v["niveau"] == "politique" for v in variants)
        for v in variants:
            if v["repetition"] == 1:
                pol = v["variante"].removesuffix("-rep-1")
                if v["prompt"] == full_prompt:
                    identical_to_full[pol] += 1
                if pol == "oracle" and len(v["retires"]) == total_chunks:
                    oracle_no_chunks += 1
        all_variants.extend(variants)

    assert len(all_variants) == 180
    for pol in ("top-3", "top-5", "oracle"):
        assert sum(1 for v in all_variants if v["variante"].startswith(f"{pol}-rep-")) == 60
    assert identical_to_full["top-5"] == 13
    assert identical_to_full["oracle"] == 1
    assert oracle_no_chunks == 6


def test_topk_keeps_distractor() -> None:
    """H1 : top-3 et top-5 gardent min(k, n) non-distracteurs, le distracteur s'il existe, et l'ordre d'origine."""
    contexts = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    importance = json.loads(DEFAULT_IMPORTANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    distractor_questions = 0
    for qid, entry in contexts["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        imp_q = importance["questions"][qid]
        imp_by_id = {c["chunk_id"]: c for c in imp_q["chunks"]}
        chunk_segs = [s for s in segs if s["type"] == "chunk"]
        non_dist_ids = [s["source"] for s in chunk_segs if not imp_by_id[s["source"]]["distracteur"]]
        dist_ids = [s["source"] for s in chunk_segs if imp_by_id[s["source"]]["distracteur"]]
        if dist_ids:
            distractor_questions += 1

        variants = {v["variante"]: v for v in build_policy_variants(qid, segs, imp_q)}
        for k, pol in ((3, "top-3"), (5, "top-5")):
            v = variants[f"{pol}-rep-1"]
            retired = set(v["retires"])
            kept_cids = [s["source"] for s in chunk_segs if s["id"] not in retired]
            kept_non_dist = [cid for cid in kept_cids if not imp_by_id[cid]["distracteur"]]
            kept_dist = [cid for cid in kept_cids if imp_by_id[cid]["distracteur"]]
            assert len(kept_non_dist) == min(k, len(non_dist_ids))
            assert kept_non_dist == non_dist_ids[:k]
            assert kept_dist == dist_ids
            # Ordre d'origine conservé dans le prompt reconstruit
            kept_segs = [s for s in segs if s["id"] not in retired]
            expected_prompt, _ = assemble_prompt(kept_segs)
            assert v["prompt"] == expected_prompt

    assert distractor_questions == 15


def test_oracle_uses_negative_delta() -> None:
    """Oracle garde exactement les chunks avec delta < 0 dans l'ordre d'origine (30 questions)."""
    contexts = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    importance = json.loads(DEFAULT_IMPORTANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    for qid, entry in contexts["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        imp_q = importance["questions"][qid]
        expected_kept = [c["chunk_id"] for c in imp_q["chunks"] if c["delta"] < 0]
        variants = {v["variante"]: v for v in build_policy_variants(qid, segs, imp_q)}
        v = variants["oracle-rep-1"]
        retired = set(v["retires"])
        kept_cids = [s["source"] for s in segs if s["type"] == "chunk" and s["id"] not in retired]
        assert kept_cids == expected_kept
        expected_prompt, _ = assemble_prompt([s for s in segs if s["id"] not in retired])
        assert v["prompt"] == expected_prompt


def test_policy_identical_prompt_hits_m4_cache(tmp_path: Path) -> None:
    """H4 : une variante politique de prompt identique au complet réutilise le cache M4 rep-1/rep-2 à 0 appel."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    contexts = json.loads(contexts_path.read_text(encoding="utf-8"))
    entry = contexts["questions"]["q01"]
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}
    segs = rebuild_segments(entry, chunks_by_id)
    full_prompt, _ = assemble_prompt(segs)
    chunk_ids = [s["source"] for s in segs if s["type"] == "chunk"]

    # Importance synthétique où les 2 chunks ont delta < 0 et sont non-distracteurs :
    # top-3, top-5 et oracle produisent tous un prompt identique au complet.
    importance_path = tmp_path / "importance.json"
    importance_path.write_text(
        json.dumps(
            {
                "questions": {
                    "q01": {
                        "reference": "juste",
                        "stable": True,
                        "rep_1": "juste",
                        "rep_2": "juste",
                        "chunks": [
                            {"chunk_id": cid, "delta": -1, "statut": "utile", "tokens": 100, "distracteur": False}
                            for cid in chunk_ids
                        ],
                    }
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    cache_path = tmp_path / "cache.json"
    cache_entries = {}
    for rep in (1, 2):
        key = compute_llm_cache_key(
            AGENT_LLM["provider"],
            AGENT_LLM["model"],
            build_llm_params({**AGENT_LLM, "repetition": rep}),
            full_prompt,
        )
        cache_entries[key] = {"text": json.dumps({"reponse": f"Réponse M4 rep-{rep}", "sources": []})}
    cache_path.write_text(json.dumps(cache_entries, ensure_ascii=False), encoding="utf-8")

    fake = FakeLLM(['{"reponse": "ne doit pas être appelé", "sources": []}'])
    out_dir = tmp_path / "out"
    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=cache_path,
        importance_path=importance_path,
        max_calls=0,
        deadline_seconds=780.0,
        niveaux=("politique",),
        llm=fake,
        sleep=lambda _: None,
    )
    assert rc == 0
    assert fake.call_count == 0
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["calls_made"] == 0
    assert summary["cache_hits"] == 6
    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 6
    assert all(r["from_cache"] is True for r in rows)


def test_ablation_retry_exhausted_stops_cleanly(tmp_path: Path) -> None:
    """HTTP 503 après épuisement des réessais : code 3, arret tracé, reprise depuis le cache."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "cache.json"
    clk = FakeClock()
    calls = 0

    def send_then_503(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        if calls <= 2:
            return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))
        return Reponse(503, {}, '{"error": {"status": "UNAVAILABLE"}}')

    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=cache_path,
        max_calls=20,
        deadline_seconds=780.0,
        niveaux=("bruit", "groupe"),
        send=send_then_503,
        env={"GEMINI_API_KEY": "fake-key"},
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc == 3

    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 2

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["arret"] == "retry_epuise HTTP 503"
    assert summary["variantes_faites"] == 2
    assert summary["variantes_restantes"] == 2

    # Relance avec send toujours 200 : les 2 premières variantes viennent du cache.
    out_dir2 = tmp_path / "out2"
    calls2 = 0

    def send_ok(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls2
        calls2 += 1
        return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))

    rc2 = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir2,
        cache_path=cache_path,
        max_calls=20,
        deadline_seconds=780.0,
        niveaux=("bruit", "groupe"),
        send=send_ok,
        env={"GEMINI_API_KEY": "fake-key"},
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc2 == 0
    assert calls2 == 2
    rows2 = [
        json.loads(line)
        for line in (out_dir2 / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows2) == 4
    assert rows2[0]["from_cache"] is True
    assert rows2[1]["from_cache"] is True
    assert rows2[2]["from_cache"] is False
    assert rows2[3]["from_cache"] is False


def test_ablation_fatal_error_still_raises(tmp_path: Path) -> None:
    """Une erreur HTTP fatale (FATAL_HTTP_CODES) continue de lever LLMCallError(classe='fatale')."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    fatal_code = min(FATAL_HTTP_CODES)
    clk = FakeClock()

    def send_fatal(method: str, url: str, body: bytes | None) -> Reponse:
        return Reponse(fatal_code, {}, '{"error": {"message": "fatal"}}')

    with pytest.raises(LLMCallError) as exc_info:
        run_ablation(
            contexts_path=contexts_path,
            questions_path=questions_path,
            out_dir=tmp_path / "out",
            cache_path=tmp_path / "cache.json",
            max_calls=10,
            deadline_seconds=780.0,
            niveaux=("bruit",),
            send=send_fatal,
            env={"GEMINI_API_KEY": "fake-key"},
            clock=clk,
            sleep=clk.sleep,
        )
    assert exc_info.value.classe == "fatale"
    assert exc_info.value.status == fatal_code


def test_ablation_summary_arret_values(tmp_path: Path) -> None:
    """summary.json['arret'] vaut None sur run fini et 'plafond' sur max_calls atteint."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    clk = FakeClock()

    def send_ok(method: str, url: str, body: bytes | None) -> Reponse:
        return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))

    out_ok = tmp_path / "out_ok"
    rc_ok = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_ok,
        cache_path=tmp_path / "cache_ok.json",
        max_calls=10,
        deadline_seconds=780.0,
        niveaux=("bruit",),
        send=send_ok,
        env={"GEMINI_API_KEY": "fake-key"},
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc_ok == 0
    summary_ok = json.loads((out_ok / "summary.json").read_text(encoding="utf-8"))
    assert "arret" in summary_ok
    assert summary_ok["arret"] is None

    out_cap = tmp_path / "out_cap"
    cap_calls = 0

    def send_transient_503(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal cap_calls
        cap_calls += 1
        if cap_calls == 1:
            return Reponse(503, {}, '{"error": {"status": "UNAVAILABLE"}}')
        return Reponse(200, {}, _gemini_ok_body('{"reponse": "ok", "sources": []}'))

    rc_cap = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_cap,
        cache_path=tmp_path / "cache_cap.json",
        max_calls=2,
        deadline_seconds=780.0,
        niveaux=("bruit",),
        send=send_transient_503,
        env={"GEMINI_API_KEY": "fake-key"},
        clock=clk,
        sleep=clk.sleep,
    )
    assert rc_cap == 3
    summary_cap = json.loads((out_cap / "summary.json").read_text(encoding="utf-8"))
    assert summary_cap["arret"] == "plafond"


def test_relevance_variants_thresholds() -> None:
    """H1 : 120 variantes pertinence sur M3, parts de tokens 55,9 % et 76,2 %, 2 et 8 sans retrait."""
    assert "pertinence" in NIVEAUX_ORDRE
    assert "pertinence" not in NIVEAUX_M4
    assert SEUILS_PERTINENCE == (0.05, 0.08)

    contexts = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    importance = json.loads(DEFAULT_IMPORTANCE_PATH.read_text(encoding="utf-8"))
    relevance = json.loads(DEFAULT_RELEVANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    all_variants: list[dict] = []
    total_chunk_tokens = 0
    kept_tokens = {"pert-05": 0, "pert-08": 0}
    unchanged_count = {"pert-05": 0, "pert-08": 0}

    for qid, entry in contexts["questions"].items():
        segs = rebuild_segments(entry, chunks_by_id)
        imp_q = importance["questions"][qid]
        rel_q = relevance["questions"][qid]
        tok_by_cid = {c["chunk_id"]: int(c["tokens"]) for c in imp_q["chunks"]}
        dist_by_cid = {c["chunk_id"]: bool(c["distracteur"]) for c in imp_q["chunks"]}
        total_chunk_tokens += sum(tok_by_cid.values())

        variants = build_relevance_variants(qid, segs, rel_q)
        assert [v["variante"] for v in variants] == [
            "pert-05-rep-1",
            "pert-05-rep-2",
            "pert-08-rep-1",
            "pert-08-rep-2",
        ]
        assert all(v["niveau"] == "pertinence" for v in variants)

        by_name = {v["variante"]: v for v in variants}
        for pol in ("pert-05", "pert-08"):
            v1 = by_name[f"{pol}-rep-1"]
            v2 = by_name[f"{pol}-rep-2"]
            assert v1["retires"] == v2["retires"]
            assert v1["prompt"] == v2["prompt"]

            retired_cids = {r.removeprefix("chunk-") for r in v1["retires"]}
            kept_cids = [c["chunk_id"] for c in imp_q["chunks"] if c["chunk_id"] not in retired_cids]

            # Distracteur jamais retiré
            for cid in retired_cids:
                assert not dist_by_cid[cid]

            # Au moins 1 chunk non distracteur gardé
            assert any(not dist_by_cid[cid] for cid in kept_cids)

            if not v1["retires"]:
                unchanged_count[pol] += 1
            kept_tokens[pol] += sum(tok_by_cid[cid] for cid in kept_cids)

        all_variants.extend(variants)

    assert len(all_variants) == 120
    assert 100.0 * kept_tokens["pert-05"] / total_chunk_tokens == pytest.approx(55.9, abs=0.1)
    assert 100.0 * kept_tokens["pert-08"] / total_chunk_tokens == pytest.approx(76.2, abs=0.1)
    assert unchanged_count["pert-05"] == 2
    assert unchanged_count["pert-08"] == 8


def test_relevance_variants_mismatch_raises() -> None:
    """H2 : ValueError si un chunk_id manque ou si l'ordre des chunks diffère du contexte."""
    contexts = json.loads(Path("data/eval/m3-repondre-contexts.json").read_text(encoding="utf-8"))
    relevance = json.loads(DEFAULT_RELEVANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    qid = "m01"
    segs = rebuild_segments(contexts["questions"][qid], chunks_by_id)
    rel_q = relevance["questions"][qid]

    # Chunk manquant
    missing_rel = {**rel_q, "chunks": rel_q["chunks"][:-1]}
    with pytest.raises(ValueError):
        build_relevance_variants(qid, segs, missing_rel)

    # Ordre différent
    reordered_rel = {**rel_q, "chunks": list(reversed(rel_q["chunks"]))}
    with pytest.raises(ValueError):
        build_relevance_variants(qid, segs, reordered_rel)


def test_default_niveaux_exclude_pertinence(tmp_path: Path) -> None:
    """Un run_ablation sans niveaux (défaut NIVEAUX_M4) ne produit aucune variante pertinence."""
    contexts_path, questions_path = _write_synthetic_fixture(tmp_path, n_questions=1)
    fake = FakeLLM(['{"reponse": "ok", "sources": []}'] * 10)
    out_dir = tmp_path / "out"
    rc = run_ablation(
        contexts_path=contexts_path,
        questions_path=questions_path,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        max_calls=20,
        deadline_seconds=780.0,
        llm=fake,
        sleep=lambda _: None,
    )
    assert rc == 0
    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert rows
    assert all(r["niveau"] != "pertinence" for r in rows)


def test_freeze_evaluer_counts(tmp_path: Path) -> None:
    """H1 : freeze_contexts(node='evaluer') filtre sur evaluer, ordonne par appel et refuse node invalide."""
    fixtures_dir = Path("tests/fixtures/m3-traces-mini")
    q_path = tmp_path / "questions_m09.json"
    q_path.write_text(json.dumps([{"id": "m09", "question": "Q m09"}]), encoding="utf-8")

    frozen = freeze_contexts(fixtures_dir, q_path, node="evaluer")
    assert frozen["node"] == "evaluer"
    entries = frozen["questions"]
    assert list(entries.keys()) == ["m09-2", "m09-3", "m09-4"]
    assert [entries[k]["rang_evaluer"] for k in entries] == [1, 2, 3]
    assert all(entries[k]["qid"] == "m09" for k in entries)
    assert all(isinstance(entries[k]["decision_m3"], bool) for k in entries)

    with pytest.raises(ValueError, match="planifier"):
        freeze_contexts(fixtures_dir, q_path, node="planifier")


def test_evaluer_contexts_rebuild_sha() -> None:
    """H1 & H2 : 53 entrées evaluer, 366 segments chunk et reconstruction SHA-256 à l'identique."""
    contexts_path = Path("data/eval/m3-evaluer-contexts.json")
    assert contexts_path.exists()
    data = json.loads(contexts_path.read_text(encoding="utf-8"))
    assert data["node"] == "evaluer"
    entries = data["questions"]
    assert len(entries) == 53

    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, data["variant"])}

    counts_by_type: dict[str, int] = {}
    for entry in entries.values():
        for seg in entry["segments"]:
            seg_type = seg["type"]
            counts_by_type[seg_type] = counts_by_type.get(seg_type, 0) + 1
            if seg_type == "chunk":
                assert "text" not in seg
            else:
                assert "text" in seg
        rebuilt = rebuild_segments(entry, chunks_by_id)
        prompt, _ = assemble_prompt(rebuilt)
        sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        assert sha == entry["prompt_sha256"]

    assert counts_by_type["chunk"] == 366
    assert counts_by_type["system"] == 53
    assert counts_by_type["question"] == 53
    assert counts_by_type["history"] == 53
    assert counts_by_type.get("tool_output", 0) == 0


def test_evaluer_contexts_decisions() -> None:
    """H3 : répartition exacte de (rang_evaluer, decision_m3) et des rangs par question."""
    data = json.loads(Path("data/eval/m3-evaluer-contexts.json").read_text(encoding="utf-8"))
    entries = data["questions"]

    by_rank_decision: dict[tuple[int, bool], int] = {}
    ranks_by_qid: dict[str, set[int]] = {}
    for entry in entries.values():
        rang = entry["rang_evaluer"]
        decision = entry["decision_m3"]
        assert isinstance(decision, bool)
        by_rank_decision[(rang, decision)] = by_rank_decision.get((rang, decision), 0) + 1
        ranks_by_qid.setdefault(entry["qid"], set()).add(rang)

    assert by_rank_decision == {
        (1, True): 13,
        (1, False): 17,
        (2, True): 11,
        (2, False): 6,
        (3, True): 1,
        (3, False): 5,
    }
    shape_counts: dict[frozenset[int], int] = {}
    for ranks in ranks_by_qid.values():
        key = frozenset(ranks)
        shape_counts[key] = shape_counts.get(key, 0) + 1
    assert shape_counts == {
        frozenset({1}): 13,
        frozenset({1, 2}): 11,
        frozenset({1, 2, 3}): 6,
    }


def test_evaluer_variants_sizes() -> None:
    """H1 & H2 : 47 contextes rang 1-2 x 8 = 376 variantes, tailles moyennes, 17 pert08 inchangés, distracteur conservé."""
    assert "evaluer" in NIVEAUX_ORDRE
    assert "evaluer" not in NIVEAUX_M4

    contexts = json.loads(DEFAULT_EVALUER_CONTEXTS_PATH.read_text(encoding="utf-8"))
    importance = json.loads(DEFAULT_IMPORTANCE_PATH.read_text(encoding="utf-8"))
    relevance = json.loads(DEFAULT_RELEVANCE_PATH.read_text(encoding="utf-8"))
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    entries_r12 = [
        (key, entry)
        for key, entry in contexts["questions"].items()
        if int(entry["rang_evaluer"]) in (1, 2)
    ]
    assert len(entries_r12) == 47

    all_variants: list[dict] = []
    tokens_by_pol: dict[str, list[int]] = {
        "ev-complet": [],
        "ev-top3": [],
        "ev-pert08": [],
        "ev-tronc400": [],
    }
    pert08_unchanged = 0

    for key, entry in entries_r12:
        qid_m3 = str(entry["qid"])
        segs = rebuild_segments(entry, chunks_by_id)
        imp_q = importance["questions"][qid_m3]
        rel_q = relevance["questions"][qid_m3]
        dist_by_cid = {c["chunk_id"]: bool(c["distracteur"]) for c in imp_q["chunks"]}

        variants = build_evaluer_variants(key, segs, imp_q, rel_q)
        assert [v["variante"] for v in variants] == [
            "ev-complet-rep-1",
            "ev-complet-rep-2",
            "ev-top3-rep-1",
            "ev-top3-rep-2",
            "ev-pert08-rep-1",
            "ev-pert08-rep-2",
            "ev-tronc400-rep-1",
            "ev-tronc400-rep-2",
        ]
        assert all(v["niveau"] == "evaluer" for v in variants)
        assert all(v["qid"] == key for v in variants)

        by_name = {v["variante"]: v for v in variants}
        for pol, tok_list in tokens_by_pol.items():
            v1 = by_name[f"{pol}-rep-1"]
            v2 = by_name[f"{pol}-rep-2"]
            assert v1["retires"] == v2["retires"]
            assert v1["prompt"] == v2["prompt"]
            tok_list.append(int(v1["tokens_est"]))
            for retired_id in v1["retires"]:
                cid = retired_id.removeprefix("chunk-")
                assert not dist_by_cid[cid]

        assert by_name["ev-complet-rep-1"]["retires"] == []
        assert by_name["ev-tronc400-rep-1"]["retires"] == []
        for s in segs:
            if s["type"] != "chunk":
                assert s["text"] in by_name["ev-tronc400-rep-1"]["prompt"]
            else:
                header = s["text"].split("\n", 1)[0] + "\n"
                assert f"{header}{s['text'][len(header):-2][:400]}\n\n" in by_name["ev-tronc400-rep-1"]["prompt"]
        if not by_name["ev-pert08-rep-1"]["retires"]:
            pert08_unchanged += 1

        all_variants.extend(variants)

    assert len(all_variants) == 376
    assert pert08_unchanged == 17
    assert sum(tokens_by_pol["ev-complet"]) / 47 == pytest.approx(2805, abs=2)
    assert sum(tokens_by_pol["ev-top3"]) / 47 == pytest.approx(1532, abs=2)
    assert sum(tokens_by_pol["ev-pert08"]) / 47 == pytest.approx(2264, abs=2)
    assert sum(tokens_by_pol["ev-tronc400"]) / 47 == pytest.approx(868, abs=2)

    # Erreur si un chunk manque dans importance_q ou relevance_q
    sample_key, sample_entry = entries_r12[0]
    sample_segs = rebuild_segments(sample_entry, chunks_by_id)
    sample_qid = str(sample_entry["qid"])
    sample_imp = importance["questions"][sample_qid]
    sample_rel = relevance["questions"][sample_qid]
    first_cid = next(s["source"] for s in sample_segs if s["type"] == "chunk")
    with pytest.raises(ValueError):
        build_evaluer_variants(
            sample_key,
            sample_segs,
            {**sample_imp, "chunks": [c for c in sample_imp["chunks"] if c["chunk_id"] != first_cid]},
            sample_rel,
        )
    with pytest.raises(ValueError):
        build_evaluer_variants(
            sample_key,
            sample_segs,
            sample_imp,
            {**sample_rel, "chunks": [c for c in sample_rel["chunks"] if c["chunk_id"] != first_cid]},
        )


def test_evaluer_plan_calls(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    """H3 : run_ablation(niveaux=('evaluer',), max_calls=0) sans cache renvoie 2 et affiche calls=376."""
    out_dir = tmp_path / "out"
    rc = run_ablation(
        niveaux=("evaluer",),
        max_calls=0,
        out_dir=out_dir,
        cache_path=tmp_path / "absent-cache.json",
    )
    captured = capsys.readouterr()
    assert rc == 2
    assert "calls=376" in captured.out
    assert not (out_dir / "ablation-answers.jsonl").exists()


def test_evaluer_assez_parsing(tmp_path: Path) -> None:
    """Parsing de assez (false, absent, non-booléen) et champs qid_m3/rang_evaluer sur réponses evaluer."""
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks = [c for c in make_chunks(pages, "fixed-1600") if len(c["text"]) > 400][:4]
    c0, c1, c2, c3 = chunks

    def _make_entry(qid: str, rang: int, decision: bool) -> dict:
        segs = [
            make_segment("system", "system", "prompt", "SYS\n"),
            make_segment("question", "question", "user", f"Question {qid} ?\n"),
            chunk_segment(c0),
            chunk_segment(c1),
            chunk_segment(c2),
            chunk_segment(c3),
            make_segment("history", "history", "agent", "planifier: q\n"),
        ]
        prompt, _ = assemble_prompt(segs)
        sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
        frozen_segs = [
            {"id": s["id"], "type": s["type"], "source": s["source"]}
            if s["type"] == "chunk"
            else {"id": s["id"], "type": s["type"], "source": s["source"], "text": s["text"]}
            for s in segs
        ]
        return {
            "qid": qid,
            "rang_evaluer": rang,
            "segments": frozen_segs,
            "prompt_sha256": sha,
            "decision_m3": decision,
        }

    eval_contexts = {
        "variant": "fixed-1600",
        "run": "test-run",
        "node": "evaluer",
        "questions": {
            "q02-2": _make_entry("q02", 1, True),
            "q01-2": _make_entry("q01", 1, False),
            "q01-4": _make_entry("q01", 3, False),
        },
    }
    eval_path = tmp_path / "evaluer-contexts.json"
    eval_path.write_text(json.dumps(eval_contexts, ensure_ascii=False), encoding="utf-8")

    imp_data = {
        "questions": {
            qid: {
                "chunks": [
                    {"chunk_id": c["id"], "distracteur": False, "delta": 0, "statut": "neutre", "tokens": 100}
                    for c in chunks
                ]
            }
            for qid in ("q01", "q02")
        }
    }
    rel_data = {
        "questions": {
            qid: {
                "chunks": [
                    {"chunk_id": c0["id"], "distracteur": False, "score_question": 0.9},
                    {"chunk_id": c1["id"], "distracteur": False, "score_question": 0.5},
                    {"chunk_id": c2["id"], "distracteur": False, "score_question": 0.4},
                    {"chunk_id": c3["id"], "distracteur": False, "score_question": 0.3},
                ]
            }
            for qid in ("q01", "q02")
        }
    }
    imp_path = tmp_path / "importance.json"
    rel_path = tmp_path / "relevance.json"
    imp_path.write_text(json.dumps(imp_data, ensure_ascii=False), encoding="utf-8")
    rel_path.write_text(json.dumps(rel_data, ensure_ascii=False), encoding="utf-8")

    # 2 entrées de rang 1/2 (q01-2 et q02-2 ; q01-4 de rang 3 exclu) × 8 = 16 variantes
    responses = [
        '{"assez": false, "raison": "chercher encore"}',
        '{"raison": "sans assez"}',
        '{"assez": "oui"}',
    ] + ['{"assez": true}'] * 13

    fake = FakeLLM(responses)
    out_dir = tmp_path / "out"
    rc = run_ablation(
        evaluer_contexts_path=eval_path,
        importance_path=imp_path,
        relevance_path=rel_path,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        max_calls=20,
        deadline_seconds=780.0,
        niveaux=("evaluer",),
        llm=fake,
        sleep=lambda _: None,
    )
    assert rc == 0

    rows = [
        json.loads(line)
        for line in (out_dir / "ablation-answers.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(rows) == 16
    assert [r["qid"] for r in rows[:8]] == ["q01-2"] * 8
    assert [r["qid"] for r in rows[8:]] == ["q02-2"] * 8
    assert all(r["qid_m3"] == "q01" and r["rang_evaluer"] == 1 for r in rows[:8])
    assert all(r["qid_m3"] == "q02" and r["rang_evaluer"] == 1 for r in rows[8:])
    assert all(r["sources"] == [] for r in rows)

    assert rows[0]["assez"] is False
    assert rows[0]["parse_error"] is False
    assert rows[0]["reponse"] == '{"assez": false, "raison": "chercher encore"}'

    assert rows[1]["assez"] is None
    assert rows[1]["parse_error"] is True
    assert rows[1]["reponse"] == '{"raison": "sans assez"}'

    assert rows[2]["assez"] is None
    assert rows[2]["parse_error"] is True
    assert rows[2]["reponse"] == '{"assez": "oui"}'

    assert rows[3]["assez"] is True
    assert rows[3]["parse_error"] is False
