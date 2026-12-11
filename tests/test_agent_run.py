"""Tests bout-en-bout du runner CLI de l'agent (M2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.llm import FakeLLM
from agent.run import run_agent
from lab.quota_probe import Reponse
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages


def _scripted_llm() -> FakeLLM:
    def responder(prompt: str) -> str:
        if "Tu dois formuler une requête de recherche" in prompt:
            return '{"requete": "arbitre hors-jeu"}'
        if "Tu dois évaluer si le contexte suffit" in prompt:
            return '{"assez": true, "action": null, "requete": null, "page": null}'
        return '{"reponse": "Réponse synthétique.", "sources": []}'

    return FakeLLM(responder)


def test_relance_zero_appel_et_traces(tmp_path: Path) -> None:
    """H5 & H7 : relance sans changement fait 0 appel réel ; chaque appel a sa trace."""
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "llm.json"
    vec_cache = tmp_path / "vectors.json"
    idx_dir = tmp_path / "index"

    fake1 = _scripted_llm()
    rc1 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=30,
        deadline_seconds=780.0,
        limit=3,
        use_fake_embedder=True,
        llm=fake1,
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
    )
    assert rc1 == 0
    summary1 = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary1["calls_made"] == 9
    assert summary1["cache_hits"] == 0
    assert summary1["questions_terminees"] == 3
    assert summary1["questions_restantes"] == 0

    traces = sorted((out_dir / "traces").glob("*.json"))
    assert len(traces) == summary1["calls_made"] + summary1["cache_hits"]
    for tpath in traces:
        tr = json.loads(tpath.read_text(encoding="utf-8"))
        assert "".join(s["text"] for s in tr["segments"]) == tr["prompt"]

    # Relance sur un nouveau dossier de sortie avec le même cache LLM
    out_dir2 = tmp_path / "out2"
    fake2 = _scripted_llm()
    rc2 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir2,
        variant="fixed-1600",
        max_calls=30,
        deadline_seconds=780.0,
        limit=3,
        use_fake_embedder=True,
        llm=fake2,
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
    )
    assert rc2 == 0
    summary2 = json.loads((out_dir2 / "summary.json").read_text(encoding="utf-8"))
    assert summary2["calls_made"] == 0
    assert summary2["cache_hits"] == 9
    assert fake2.call_count == 0


def test_reprise_apres_echeance(tmp_path: Path) -> None:
    """H10 : arrêt code 3 après 2 questions sur 5, puis reprise jusqu'à 5 sans doublon."""
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "llm.json"
    vec_cache = tmp_path / "vectors.json"
    idx_dir = tmp_path / "index"

    now = [0.0]

    def clock() -> float:
        return now[0]

    def responder(prompt: str) -> str:
        if "Tu dois formuler une requête de recherche" in prompt:
            return '{"requete": "hors-jeu"}'
        if "Tu dois évaluer si le contexte suffit" in prompt:
            return '{"assez": true, "action": null, "requete": null, "page": null}'
        # Avance l'horloge à la fin de chaque question (au nœud repondre)
        now[0] += 5.0
        return '{"reponse": "Ok.", "sources": []}'

    rc1 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=50,
        deadline_seconds=10.0,
        limit=5,
        use_fake_embedder=True,
        llm=FakeLLM(responder),
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        clock=clock,
        sleep=lambda _: None,
    )
    assert rc1 == 3
    lines1 = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines1) == 2
    summary1 = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary1["questions_terminees"] == 2
    assert summary1["questions_restantes"] == 3

    # Reprise sans échéance
    rc2 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=50,
        deadline_seconds=780.0,
        limit=5,
        use_fake_embedder=True,
        llm=FakeLLM(responder),
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
    )
    assert rc2 == 0
    lines2 = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines2) == 5
    qids = [json.loads(line)["qid"] for line in lines2]
    assert len(set(qids)) == 5


def test_cle_absente_des_sorties(tmp_path: Path, capsys) -> None:
    """H9 : la clé API factice n'apparaît dans aucun fichier de sortie, cache ou stdout."""
    secret = "SUPER_SECRET_GEMINI_KEY_999"
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "llm.json"
    vec_cache = tmp_path / "vectors.json"
    idx_dir = tmp_path / "index"

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        req_text = body.decode("utf-8") if body else ""
        if "Tu dois formuler une requête de recherche" in req_text:
            ans = '{"requete": "faute"}'
        elif "Tu dois évaluer si le contexte suffit" in req_text:
            ans = '{"assez": true, "action": null, "requete": null, "page": null}'
        else:
            ans = '{"reponse": "Réponse.", "sources": []}'
        payload = {
            "candidates": [{"content": {"parts": [{"text": ans}]}}],
            "usageMetadata": {
                "promptTokenCount": 40,
                "candidatesTokenCount": 12,
                "totalTokenCount": 52,
            },
        }
        return Reponse(200, {}, json.dumps(payload))

    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=20,
        deadline_seconds=780.0,
        limit=2,
        use_fake_embedder=True,
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
        send=mock_send,
        env={"GEMINI_API_KEY": secret},
    )
    assert rc == 0
    captured = capsys.readouterr()
    assert secret not in captured.out
    assert secret not in captured.err
    assert secret not in cache_path.read_text(encoding="utf-8")
    for path in out_dir.rglob("*"):
        if path.is_file():
            assert secret not in path.read_text(encoding="utf-8")


def test_segments_egaux_prompt_tous_chemins(tmp_path: Path) -> None:
    """H-F1 & H-F2 : concat(segments) == prompt sur les 40 questions et les 4 chemins."""
    questions = json.loads(Path("data/questions.json").read_text(encoding="utf-8"))
    assert len(questions) == 40
    by_question = {
        q["question"]: (i, q["id"], int(q["needs"][0]["page"]))
        for i, q in enumerate(questions)
    }
    calls_by_qid: dict[str, int] = {}

    def responder(prompt: str) -> str:
        matched = next(
            (meta for q_text, meta in by_question.items() if f"Question : {q_text}\n" in prompt),
            None,
        )
        assert matched is not None, "Question introuvable dans le prompt"
        idx, qid, need_page = matched
        calls_by_qid[qid] = calls_by_qid.get(qid, 0) + 1

        if "Tu dois formuler une requête de recherche" in prompt:
            return '{"requete": "lois du jeu"}'
        if "Tu dois évaluer si le contexte suffit" in prompt:
            mod = idx % 4
            has_tool = "outil:" in prompt
            if mod == 0:
                return '{"assez": true, "action": null, "requete": null, "page": null}'
            if mod == 1:
                if not has_tool:
                    return json.dumps(
                        {"assez": False, "action": "lire_page", "requete": None, "page": need_page}
                    )
                return '{"assez": true, "action": null, "requete": null, "page": null}'
            if mod == 2:
                if not has_tool:
                    return '{"assez": false, "action": "chercher", "requete": "arbitre penalty", "page": null}'
                return '{"assez": true, "action": null, "requete": null, "page": null}'
            if "outil: lire_page" not in prompt:
                return json.dumps(
                    {"assez": False, "action": "lire_page", "requete": None, "page": need_page}
                )
            return '{"assez": false, "action": "chercher", "requete": "corner fautes", "page": null}'
        return '{"reponse": "Réponse synthétique.", "sources": []}'

    out_dir = tmp_path / "out"
    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=200,
        deadline_seconds=780.0,
        limit=None,
        use_fake_embedder=True,
        llm=FakeLLM(responder),
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
    )
    assert rc == 0
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["questions_terminees"] == 40
    assert summary["questions_restantes"] == 0

    all_traces = sorted((out_dir / "traces").glob("*.json"))
    assert len(all_traces) == sum(calls_by_qid.values())

    for q in questions:
        qid = q["id"]
        q_traces = list((out_dir / "traces").glob(f"{qid}-*.json"))
        assert len(q_traces) == calls_by_qid[qid]
        assert calls_by_qid[qid] <= 5

    has_tool_output = False
    has_history = False
    for tpath in all_traces:
        tr = json.loads(tpath.read_text(encoding="utf-8"))
        assert "".join(s["text"] for s in tr["segments"]) == tr["prompt"]
        types = {s["type"] for s in tr["segments"]}
        if "tool_output" in types:
            has_tool_output = True
        if "history" in types:
            has_history = True

    assert has_tool_output
    assert has_history


def _gemini_ok_response(prompt_text: str) -> Reponse:
    if "Tu dois formuler une requête de recherche" in prompt_text:
        text = '{"requete": "arbitre hors-jeu"}'
    elif "Tu dois évaluer si le contexte suffit" in prompt_text:
        text = '{"assez": true, "action": null, "requete": null, "page": null}'
    else:
        text = '{"reponse": "Réponse synthétique.", "sources": []}'
    payload = {
        "candidates": [{"content": {"parts": [{"text": text}]}}],
        "usageMetadata": {
            "promptTokenCount": 10,
            "candidatesTokenCount": 5,
            "totalTokenCount": 15,
        },
    }
    return Reponse(200, {}, json.dumps(payload))


def _prompt_from_body(body: bytes | None) -> str:
    if not body:
        return ""
    data = json.loads(body.decode("utf-8"))
    return str(data["contents"][0]["parts"][0]["text"])


def test_question_en_echec_puis_succes(tmp_path: Path) -> None:
    """1 question en échec 503 puis 1 succès : continue, écrit errors.jsonl et renvoie code 3."""
    out_dir = tmp_path / "out"
    calls = 0

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        if calls <= 5:
            return Reponse(503, {}, '{"error": {"message": "high demand"}}')
        return _gemini_ok_response(_prompt_from_body(body))

    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=20,
        deadline_seconds=780.0,
        limit=2,
        use_fake_embedder=True,
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
        send=mock_send,
    )
    assert rc == 3
    answers = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    errors = (out_dir / "errors.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(answers) == 1
    assert len(errors) == 1
    err = json.loads(errors[0])
    assert err["status"] == 503
    assert err["essais"] == 5
    assert "high demand" in err["corps"]
    traces_err = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in (out_dir / "traces").glob("*.json")
        if json.loads(p.read_text(encoding="utf-8")).get("error") is not None
    ]
    assert len(traces_err) == 1
    assert traces_err[0]["error"]["status"] == 503


def test_trois_echecs_affilee_code_4(tmp_path: Path) -> None:
    """3 échecs consécutifs arrêtent immédiatement le run avec code 4."""
    out_dir = tmp_path / "out"
    calls = 0

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(503, {}, "saturation")

    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=30,
        deadline_seconds=780.0,
        limit=4,
        use_fake_embedder=True,
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
        send=mock_send,
    )
    assert rc == 4
    assert calls == 15
    errors = (out_dir / "errors.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(errors) == 3
    answers = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(answers) == 0


def test_401_arret_immediat_code_4(tmp_path: Path) -> None:
    """Une erreur fatale 401 arrête immédiatement dès la 1re question avec code 4."""
    out_dir = tmp_path / "out"
    calls = 0

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(401, {}, "unauthorized")

    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=20,
        deadline_seconds=780.0,
        limit=3,
        use_fake_embedder=True,
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
        send=mock_send,
    )
    assert rc == 4
    assert calls == 1
    errors = (out_dir / "errors.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(errors) == 1
    assert json.loads(errors[0])["status"] == 401


def test_question_en_echec_retentee_a_la_reprise(tmp_path: Path) -> None:
    """H7 : une question en échec n'est pas marquée faite et est retentée à la reprise."""
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "llm.json"
    vec_cache = tmp_path / "vectors.json"
    idx_dir = tmp_path / "index"
    calls_run1 = 0

    def mock_send_run1(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls_run1
        calls_run1 += 1
        if calls_run1 <= 5:
            return Reponse(503, {}, "high demand")
        return _gemini_ok_response(_prompt_from_body(body))

    rc1 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=30,
        deadline_seconds=780.0,
        limit=2,
        use_fake_embedder=True,
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
        send=mock_send_run1,
    )
    assert rc1 == 3

    calls_run2 = 0

    def mock_send_run2(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls_run2
        calls_run2 += 1
        return _gemini_ok_response(_prompt_from_body(body))

    rc2 = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=30,
        deadline_seconds=780.0,
        limit=2,
        use_fake_embedder=True,
        cache_path=cache_path,
        vector_cache_path=vec_cache,
        index_dir=idx_dir,
        sleep=lambda _: None,
        send=mock_send_run2,
    )
    assert rc2 == 0
    assert calls_run2 == 3
    answers = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    qids = [json.loads(line)["qid"] for line in answers]
    assert len(qids) == 2
    assert len(set(qids)) == 2


def test_run_agent_m3_trace_distracteur(tmp_path: Path) -> None:
    """run_agent sur questions-m3.json trace distractor_id et deja_recupere sur les 15 pairs."""
    out_dir = tmp_path / "out"
    questions = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    by_qid = {q["id"]: q for q in questions}
    pages = load_pages(Path(DEFAULT_PAGES_PATH))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, "fixed-1600")}

    rc = run_agent(
        questions_path=Path("data/questions-m3.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=150,
        deadline_seconds=780.0,
        limit=None,
        use_fake_embedder=True,
        llm=_scripted_llm(),
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
    )
    assert rc == 0

    lines = (out_dir / "answers.jsonl").read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 30

    even_count = 0
    odd_count = 0
    for line in lines:
        row = json.loads(line)
        qid = row["qid"]
        q = by_qid[qid]
        if "distractor" in q:
            even_count += 1
            expected_cid = q["distractor"]["chunk_id"]
            assert row["distractor_id"] == expected_cid
            assert isinstance(row["distracteur_deja_recupere"], bool)
            rep_traces = [
                json.loads((out_dir / "traces" / f"{tid}.json").read_text(encoding="utf-8"))
                for tid in row["trace_ids"]
            ]
            rep_prompts = [tr["prompt"] for tr in rep_traces if tr["node"] == "repondre"]
            assert any(chunks_by_id[expected_cid]["text"] in p for p in rep_prompts)
        else:
            odd_count += 1
            assert "distractor_id" not in row
            assert "distracteur_deja_recupere" not in row

    assert even_count == 15
    assert odd_count == 15


def test_distracteur_variante_incompatible_refusee(tmp_path: Path) -> None:
    """run_agent avec distracteurs et variant != fixed-1600 lève ValueError sans appel LLM."""
    out_dir = tmp_path / "out"
    fake = _scripted_llm()

    with pytest.raises(ValueError, match="fixed-800"):
        run_agent(
            questions_path=Path("data/questions-m3.json"),
            out_dir=out_dir,
            variant="fixed-800",
            max_calls=150,
            deadline_seconds=780.0,
            limit=None,
            use_fake_embedder=True,
            llm=fake,
            cache_path=tmp_path / "llm.json",
            vector_cache_path=tmp_path / "vectors.json",
            index_dir=tmp_path / "index",
            sleep=lambda _: None,
        )

    assert fake.call_count == 0
    traces_dir = out_dir / "traces"
    assert not traces_dir.exists() or list(traces_dir.glob("*")) == []


def test_run_politique_summary(tmp_path: Path) -> None:
    """run_agent avec politique='evaluer-m5' écrit 'politique': 'evaluer-m5' dans summary.json."""
    out_dir = tmp_path / "out"
    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=20,
        deadline_seconds=780.0,
        limit=2,
        use_fake_embedder=True,
        llm=_scripted_llm(),
        cache_path=tmp_path / "llm.json",
        vector_cache_path=tmp_path / "vectors.json",
        index_dir=tmp_path / "index",
        sleep=lambda _: None,
        politique="evaluer-m5",
    )
    assert rc == 0
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["politique"] == "evaluer-m5"
