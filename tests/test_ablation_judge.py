"""Tests unitaires du juge d'ablation M4c — sans appel réseau."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from lab.ablation import (
    DEFAULT_CONTEXTS_PATH,
    DEFAULT_QUESTIONS_M3_PATH,
    build_variants,
    rebuild_segments,
)
from lab.ablation_judge import (
    DEFAULT_M4_ANSWERS_PATH,
    run_ablation_judge,
)
from lab.judge_probe import build_judge_prompt
from lab.quota_probe import Reponse
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages

M4_ANSWERS_SHA256 = "2a8faee66e9badfa593d8c6747f4646ac29a078fb56c751157acc76670d0038f"


class FakeClock:
    """Horloge déterministe injectable pour mesurer les latences et simuler les pauses."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def _gemini_ok_body(
    text: str,
    *,
    prompt_tokens: int = 120,
    output_tokens: int = 25,
) -> str:
    """Construit un corps JSON valide de réponse Gemini generateContent."""
    usage = {
        "promptTokenCount": prompt_tokens,
        "candidatesTokenCount": output_tokens,
        "totalTokenCount": prompt_tokens + output_tokens,
    }
    return json.dumps(
        {"candidates": [{"content": {"parts": [{"text": text}]}}], "usageMetadata": usage},
        ensure_ascii=False,
    )


def _write_questions_fixture(tmp_path: Path, count: int = 2) -> Path:
    """Écrit un jeu minimal de questions M3 dans tmp_path."""
    questions = [
        {
            "id": f"m{i:02d}",
            "question": f"Question {i} ?",
            "type": "multi",
            "needs": [{"page": 10 + i, "anchor": f"Ancre {i}"}],
            "answer": f"Réponse attendue {i}.",
        }
        for i in range(1, count + 1)
    ]
    q_path = tmp_path / "questions.json"
    q_path.write_text(json.dumps(questions, ensure_ascii=False), encoding="utf-8")
    return q_path


def _write_answers_fixture(tmp_path: Path, rows: list[dict[str, object]]) -> Path:
    """Écrit un fichier JSONL de réponses d'ablation dans tmp_path."""
    a_path = tmp_path / "answers.jsonl"
    a_path.write_text(
        "\n".join(json.dumps(r, ensure_ascii=False) for r in rows) + "\n",
        encoding="utf-8",
    )
    return a_path


def test_m4_answers_couvre_toutes_les_variantes() -> None:
    """Vérifie H1 : SHA-256 figé, 345 couples distincts et couverture exacte des 30 contextes."""
    raw_bytes = DEFAULT_M4_ANSWERS_PATH.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == M4_ANSWERS_SHA256

    rows = [json.loads(line) for line in raw_bytes.decode("utf-8").splitlines() if line.strip()]
    assert len(rows) == 345
    actual_pairs = {(str(r["qid"]), str(r["variante"])) for r in rows}
    assert len(actual_pairs) == 345

    contexts = json.loads(DEFAULT_CONTEXTS_PATH.read_text(encoding="utf-8"))
    questions = json.loads(DEFAULT_QUESTIONS_M3_PATH.read_text(encoding="utf-8"))
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, contexts["variant"])}

    expected_pairs: set[tuple[str, str]] = set()
    for q in questions:
        qid = str(q["id"])
        segs = rebuild_segments(contexts["questions"][qid], chunks_by_id)
        for variant in build_variants(qid, segs):
            expected_pairs.add((qid, str(variant["variante"])))

    assert actual_pairs == expected_pairs


def test_ablation_judge_prompt_identique_judge_probe(tmp_path: Path) -> None:
    """Vérifie H2 : le prompt envoyé au juge contient exactement build_judge_prompt."""
    q_path = _write_questions_fixture(tmp_path, count=1)
    question = json.loads(q_path.read_text(encoding="utf-8"))[0]
    reponse_text = "Réponse de l'agent sur le terrain."
    a_path = _write_answers_fixture(
        tmp_path,
        [{"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": reponse_text}],
    )
    captured_bodies: list[dict[str, object]] = []
    clk = FakeClock()

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        assert body is not None
        captured_bodies.append(json.loads(body.decode("utf-8")))
        clk.advance(0.1)
        payload = json.dumps({"note": "juste", "justification": "OK."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=tmp_path / "out",
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 0
    assert len(captured_bodies) == 1
    sent_text = captured_bodies[0]["contents"][0]["parts"][0]["text"]
    assert sent_text == build_judge_prompt(question, reponse_text)


def test_ablation_judge_reponses_identiques_un_seul_appel(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Vérifie H3 : 3 lignes dont 2 identiques pour le même qid -> plan calls=2, 2 appels, 3 notes."""
    q_path = _write_questions_fixture(tmp_path, count=1)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "Même réponse."},
            {"qid": "m01", "variante": "rep-2", "niveau": "bruit", "reponse": "Même réponse."},
            {"qid": "m01", "variante": "sans-chunks", "niveau": "groupe", "reponse": "Autre réponse."},
        ],
    )
    out_dir = tmp_path / "out"
    clk = FakeClock()
    calls = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        clk.advance(0.05)
        payload = json.dumps({"note": "partiel", "justification": "Partiel."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    captured = capsys.readouterr().out
    assert "calls=2" in captured
    assert rc == 0
    assert calls == 2

    notes = [
        json.loads(line)
        for line in (out_dir / "notes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(notes) == 3
    assert [n["from_cache"] for n in notes] == [False, True, False]

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["calls_made"] == 2
    assert summary["cache_hits"] == 1
    assert summary["prompts_distincts"] == 2
    assert summary["couples_total"] == 3
    assert summary["couples_notes"] == 3


def test_ablation_judge_relance_zero_appel(tmp_path: Path) -> None:
    """Vérifie H4 : une 2e exécution sur le même cache fait 0 appel et produit les mêmes notes."""
    q_path = _write_questions_fixture(tmp_path, count=2)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R1"},
            {"qid": "m02", "variante": "rep-1", "niveau": "bruit", "reponse": "R2"},
        ],
    )
    cache_path = tmp_path / "cache.json"
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    clk = FakeClock()

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.05)
        payload = json.dumps({"note": "juste", "justification": "Exact."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc1 = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out1,
        cache_path=cache_path,
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )
    assert rc1 == 0

    def forbidden_send(method: str, url: str, body: bytes | None) -> Reponse:
        raise AssertionError("Aucun appel réseau ne doit partir lors d'une relance cachée.")

    rc2 = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out2,
        cache_path=cache_path,
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=forbidden_send,
        env={},
    )
    assert rc2 == 0

    notes1 = [json.loads(l) for l in (out1 / "notes.jsonl").read_text(encoding="utf-8").splitlines()]
    notes2 = [json.loads(l) for l in (out2 / "notes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(n["qid"], n["variante"], n["note"]) for n in notes1] == [
        (n["qid"], n["variante"], n["note"]) for n in notes2
    ]
    assert all(n["from_cache"] is True for n in notes2)

    summary2 = json.loads((out2 / "summary.json").read_text(encoding="utf-8"))
    assert summary2["calls_made"] == 0
    assert summary2["cache_hits"] == 2
    assert summary2["couples_notes"] == 2
    assert summary2["couples_restants"] == 0


def test_ablation_judge_refuse_plan_trop_grand(tmp_path: Path) -> None:
    """Un plafond max_calls < appels prévus renvoie code 2 avec 0 appel et sans notes.jsonl."""
    q_path = _write_questions_fixture(tmp_path, count=2)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R1"},
            {"qid": "m02", "variante": "rep-1", "niveau": "bruit", "reponse": "R2"},
        ],
    )
    out_dir = tmp_path / "out"
    calls = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(200, {}, _gemini_ok_body('{"note": "juste", "justification": "ok"}'))

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=1,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        send=fake_send,
        env={},
    )

    assert rc == 2
    assert calls == 0
    assert not (out_dir / "notes.jsonl").exists()


def test_ablation_judge_arret_partiel_code_3(tmp_path: Path) -> None:
    """Un plafond atteint en cours (réessai 503) renvoie code 3 avec couples_restants > 0."""
    q_path = _write_questions_fixture(tmp_path, count=2)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R1"},
            {"qid": "m02", "variante": "rep-1", "niveau": "bruit", "reponse": "R2"},
        ],
    )
    out_dir = tmp_path / "out"
    clk = FakeClock(start=100.0)
    responses = iter(
        [
            Reponse(503, {}, json.dumps({"error": {"status": "UNAVAILABLE"}})),
            Reponse(200, {}, _gemini_ok_body(json.dumps({"note": "juste", "justification": "OK."}))),
        ]
    )

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.05)
        return next(responses)

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=2,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 3
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["calls_made"] == 2
    assert summary["couples_total"] == 2
    assert summary["couples_notes"] == 1
    assert summary["couples_restants"] == 1


def test_ablation_judge_doublon_refuse(tmp_path: Path) -> None:
    """Un couple (qid, variante) en double lève ValueError avant tout appel."""
    q_path = _write_questions_fixture(tmp_path, count=1)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R1"},
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R2"},
        ],
    )
    calls = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(200, {}, _gemini_ok_body('{"note": "juste", "justification": "ok"}'))

    with pytest.raises(ValueError, match="rep-1"):
        run_ablation_judge(
            model="gemma-4-26b-a4b-it",
            max_calls=10,
            deadline_seconds=660.0,
            out_dir=tmp_path / "out",
            cache_path=tmp_path / "cache.json",
            questions_path=q_path,
            answers_path=a_path,
            send=fake_send,
            env={},
        )

    assert calls == 0


def test_ablation_judge_notes_par_niveau(tmp_path: Path) -> None:
    """summary.json['notes_par_niveau'] compte correctement un mélange de niveaux et de notes."""
    q_path = _write_questions_fixture(tmp_path, count=1)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R-bruit-1"},
            {"qid": "m01", "variante": "rep-2", "niveau": "bruit", "reponse": "R-bruit-2"},
            {"qid": "m01", "variante": "sans-chunks", "niveau": "groupe", "reponse": "R-groupe"},
            {"qid": "m01", "variante": "sans-chunk-1", "niveau": "chunk", "reponse": "R-chunk"},
        ],
    )
    out_dir = tmp_path / "out"
    clk = FakeClock()
    notes_seq = iter(["juste", "partiel", "faux", "juste"])

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.05)
        note = next(notes_seq)
        payload = json.dumps({"note": note, "justification": f"Note {note}."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 0
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["notes_par_niveau"] == {
        "bruit": {"juste": 1, "partiel": 1, "faux": 0},
        "groupe": {"juste": 0, "partiel": 0, "faux": 1},
        "chunk": {"juste": 1, "partiel": 0, "faux": 0},
    }
    assert summary["notes"] == {"juste": 2, "partiel": 1, "faux": 1}


def test_ablation_judge_sans_secret_dans_sorties(tmp_path: Path) -> None:
    """La clé API factice présente dans env n'apparaît dans aucun fichier de sortie."""
    q_path = _write_questions_fixture(tmp_path, count=1)
    secret = "SECRET-JUDGE-M4-XYZ"
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R1"},
            {"qid": "m01", "variante": "sans-chunks", "niveau": "groupe", "reponse": "R2"},
        ],
    )
    out_dir = tmp_path / "out"
    clk = FakeClock()
    responses = iter(
        [
            Reponse(
                200,
                {},
                _gemini_ok_body(
                    json.dumps(
                        {"note": "juste", "justification": f"OK {secret}"},
                        ensure_ascii=False,
                    )
                    + f" {secret}"
                ),
            ),
            Reponse(
                400,
                {},
                json.dumps(
                    {
                        "error": {
                            "code": 400,
                            "status": f"INVALID_{secret}",
                            "message": f"Key {secret} rejected",
                        }
                    }
                ),
            ),
        ]
    )

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.01)
        return next(responses)

    run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={"GEMINI_API_KEY": secret},
    )

    for expected_file in ("notes.jsonl", "calls.jsonl", "summary.json"):
        path = out_dir / expected_file
        assert path.exists()
        assert secret not in path.read_text(encoding="utf-8"), f"Secret trouvé dans {path}"


def test_judge_accepts_politique_level(tmp_path: Path) -> None:
    """H5 : le juge trie bruit avant politique et note correctement les variantes politique."""
    q_path = _write_questions_fixture(tmp_path, count=2)
    a_path = _write_answers_fixture(
        tmp_path,
        [
            {"qid": "m02", "variante": "top-3-rep-1", "niveau": "politique", "reponse": "R-pol-2"},
            {"qid": "m01", "variante": "top-3-rep-1", "niveau": "politique", "reponse": "R-pol-1"},
            {"qid": "m01", "variante": "rep-1", "niveau": "bruit", "reponse": "R-bruit-1"},
        ],
    )
    out_dir = tmp_path / "out"
    clk = FakeClock()
    notes_seq = iter(["juste", "partiel", "faux"])

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.05)
        note = next(notes_seq)
        payload = json.dumps({"note": note, "justification": f"Note {note}."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_ablation_judge(
        model="gemma-4-26b-a4b-it",
        max_calls=10,
        deadline_seconds=660.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 0
    notes = [
        json.loads(line)
        for line in (out_dir / "notes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert [(n["niveau"], n["qid"], n["variante"], n["note"]) for n in notes] == [
        ("bruit", "m01", "rep-1", "juste"),
        ("politique", "m01", "top-3-rep-1", "partiel"),
        ("politique", "m02", "top-3-rep-1", "faux"),
    ]
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["couples_notes"] == 3
    assert summary["notes_par_niveau"]["politique"] == {"juste": 0, "partiel": 1, "faux": 1}
