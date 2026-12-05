"""Tests unitaires de la sonde du juge Gemma 4 (M3a) — sans appel réseau."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from lab.judge_probe import (
    DEFAULT_ANSWERS_PATH,
    DEFAULT_QUESTIONS_PATH,
    _parse_args,
    build_judge_config,
    parse_note,
    run_judge_probe,
)
from lab.quota_probe import Reponse


class FakeClock:
    """Horloge déterministe injectable pour mesurer les latences et simuler les pauses."""

    def __init__(self, start: float = 1000.0, step_on_call: float = 0.05) -> None:
        self.now = start
        self.step_on_call = step_on_call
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
    thought_parts: int = 0,
    prompt_tokens: int = 120,
    output_tokens: int = 25,
    thoughts_tokens: int | None = None,
) -> str:
    """Construit un corps JSON valide de réponse Gemini generateContent."""
    parts: list[dict[str, object]] = [
        {"text": f"réflexion {i}", "thought": True} for i in range(thought_parts)
    ]
    parts.append({"text": text})
    usage: dict[str, int] = {
        "promptTokenCount": prompt_tokens,
        "candidatesTokenCount": output_tokens,
        "totalTokenCount": prompt_tokens + output_tokens + (thoughts_tokens or 0),
    }
    if thoughts_tokens is not None:
        usage["thoughtsTokenCount"] = thoughts_tokens
    return json.dumps(
        {"candidates": [{"content": {"parts": parts}}], "usageMetadata": usage},
        ensure_ascii=False,
    )


def _write_single_question_fixture(tmp_path: Path) -> tuple[Path, Path]:
    """Crée un jeu minimal de 1 question et 1 réponse dans tmp_path."""
    q_path = tmp_path / "questions.json"
    a_path = tmp_path / "answers.jsonl"
    q_path.write_text(
        json.dumps(
            [
                {
                    "id": "q01",
                    "question": "Question test ?",
                    "type": "single",
                    "needs": [{"page": 10, "anchor": "Ancre test"}],
                    "answer": "Réponse attendue.",
                }
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    a_path.write_text(
        json.dumps({"qid": "q01", "reponse": "Réponse agent."}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return q_path, a_path


def test_judge_uses_cached_client_with_judge_config(tmp_path: Path) -> None:
    """L'URL envoyée cible models/<model>:generateContent et la note retournée est enregistrée."""
    q_path, a_path = _write_single_question_fixture(tmp_path)
    out_dir = tmp_path / "out"
    cache_path = tmp_path / "cache.json"
    urls: list[str] = []
    clk = FakeClock()

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        urls.append(url)
        clk.advance(0.12)
        payload = json.dumps({"note": "juste", "justification": "Exacte."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=10,
        deadline_seconds=780.0,
        out_dir=out_dir,
        cache_path=cache_path,
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 0
    assert len(urls) == 1
    assert "models/gemma-4-31b-it:generateContent" in urls[0]
    notes = [json.loads(line) for line in (out_dir / "notes.jsonl").read_text(encoding="utf-8").splitlines()]
    assert len(notes) == 1
    assert notes[0]["qid"] == "q01"
    assert notes[0]["note"] == "juste"
    assert notes[0]["justification"] == "Exacte."
    assert notes[0]["from_cache"] is False


def test_judge_rerun_makes_zero_calls(tmp_path: Path) -> None:
    """Une 2e exécution sur le même cache fait 0 appel réel et 40 hits cache."""
    cache_path = tmp_path / "judge-cache.json"
    out1 = tmp_path / "out1"
    out2 = tmp_path / "out2"
    clk = FakeClock()
    send_count = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal send_count
        send_count += 1
        clk.advance(0.05)
        payload = json.dumps({"note": "partiel", "justification": "Incomplet."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc1 = run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=200,
        deadline_seconds=780.0,
        out_dir=out1,
        cache_path=cache_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )
    assert rc1 == 0
    assert send_count == 40

    def forbidden_send(method: str, url: str, body: bytes | None) -> Reponse:
        raise AssertionError("Aucun appel réseau ne doit partir lors d'une relance cachée.")

    rc2 = run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=200,
        deadline_seconds=780.0,
        out_dir=out2,
        cache_path=cache_path,
        clock=clk,
        sleep=clk.sleep,
        send=forbidden_send,
        env={},
    )
    assert rc2 == 0
    summary2 = json.loads((out2 / "summary.json").read_text(encoding="utf-8"))
    assert summary2["calls_made"] == 0
    assert summary2["cache_hits"] == 40
    assert summary2["questions_notees"] == 40


def test_parse_note_takes_last_json_object() -> None:
    """Un faux JSON dans le raisonnement suivi du vrai JSON lit la dernière note."""
    text = (
        'Brouillon : {"exemple": 1, "note": "faux"} mais en relisant la page 117, '
        'c\'est correct.\n```json\n{"note": "juste", "justification": "Ancre présente."}\n```'
    )
    parsed = parse_note(text)
    assert parsed == {"note": "juste", "justification": "Ancre présente."}


def test_parse_note_invalid_returns_none() -> None:
    """Renvoie None si aucun objet, si JSON cassé ou si note vaut « bof »."""
    assert parse_note("Réponse sans aucun objet JSON.") is None
    assert parse_note('{"note": "juste", "justification": "tronquée') is None
    assert parse_note('{"note": "bof", "justification": "Hors barème."}') is None


def test_judge_refuses_plan_over_max_calls(tmp_path: Path) -> None:
    """--max-calls 10 sur 40 questions non cachées renvoie code 2 et 0 appel envoyé."""
    calls = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(200, {}, _gemini_ok_body('{"note": "juste", "justification": "ok"}'))

    rc = run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=10,
        deadline_seconds=780.0,
        out_dir=tmp_path / "out",
        cache_path=tmp_path / "cache.json",
        send=fake_send,
        env={},
    )

    assert rc == 2
    assert calls == 0


def test_judge_stops_model_on_404(tmp_path: Path) -> None:
    """Sur HTTP 404, 1 seule tentative part, le modèle s'arrête sans exception et modele_absent=True."""
    out_dir = tmp_path / "out"
    clk = FakeClock()
    attempts = 0

    def send_404(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal attempts
        attempts += 1
        clk.advance(0.02)
        return Reponse(
            404,
            {},
            json.dumps({"error": {"code": 404, "message": "Not found", "status": "NOT_FOUND"}}),
        )

    rc = run_judge_probe(
        model="gemma-4-26b-it",
        max_calls=200,
        deadline_seconds=780.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        clock=clk,
        sleep=clk.sleep,
        send=send_404,
        env={},
    )

    assert rc == 0
    assert attempts == 1
    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["modele_absent"] is True
    assert summary["tentatives"] == 1
    assert summary["questions_en_echec"] == 1
    assert summary["questions_restantes"] == 39


def test_recording_send_logs_each_attempt(tmp_path: Path) -> None:
    """503, 503 puis 200 sur une question journalisent 3 lignes et comptent thought: true."""
    q_path, a_path = _write_single_question_fixture(tmp_path)
    out_dir = tmp_path / "out"
    clk = FakeClock()
    responses = iter(
        [
            Reponse(503, {}, json.dumps({"error": {"status": "UNAVAILABLE"}})),
            Reponse(503, {}, json.dumps({"error": {"status": "UNAVAILABLE"}})),
            Reponse(
                200,
                {},
                _gemini_ok_body(
                    '{"note": "faux", "justification": "Contradiction."}',
                    thought_parts=2,
                    prompt_tokens=200,
                    output_tokens=30,
                    thoughts_tokens=85,
                ),
            ),
        ]
    )

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.25)
        return next(responses)

    rc = run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=10,
        deadline_seconds=780.0,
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
    calls = [json.loads(line) for line in (out_dir / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [c["status"] for c in calls] == [503, 503, 200]
    assert calls[0]["error_status"] == "UNAVAILABLE"
    assert calls[0]["latency_ms"] == 250.0
    assert calls[2]["n_parts_thought"] == 2
    assert calls[2]["usage"]["raisonnement"] == 85
    assert calls[2]["error_status"] is None

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["tentatives"] == 3
    assert summary["statuts"]["503"] == 2
    assert summary["statuts"]["200"] == 1
    assert summary["tokens"]["raisonnement"] == 85


def test_outputs_never_contain_api_key(tmp_path: Path) -> None:
    """Aucune sortie dans DIR ne contient GEMINI_API_KEY même si un corps d'erreur l'expose."""
    q_path, a_path = _write_single_question_fixture(tmp_path)
    out_dir = tmp_path / "out"
    clk = FakeClock()
    secret = "SECRET-TEST-123"

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.01)
        return Reponse(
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
        )

    run_judge_probe(
        model="gemma-4-31b-it",
        max_calls=10,
        deadline_seconds=780.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=q_path,
        answers_path=a_path,
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={"GEMINI_API_KEY": secret},
    )

    files = [p for p in out_dir.rglob("*") if p.is_file()]
    assert files
    for path in files:
        content = path.read_text(encoding="utf-8")
        assert secret not in content, f"Secret trouvé dans {path}"


def test_m2_answers_snapshot_matches_questions() -> None:
    """Les 40 lignes de data/eval/m2-answers.jsonl correspondent aux 40 id de data/questions.json."""
    questions = json.loads(Path("data/questions.json").read_text(encoding="utf-8"))
    lines = [
        json.loads(line)
        for line in Path("data/eval/m2-answers.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    assert len(questions) == 40
    assert len(lines) == 40
    assert {q["id"] for q in questions} == {row["qid"] for row in lines}
    for row in lines:
        assert isinstance(row.get("reponse"), str) and row["reponse"].strip()


def test_judge_config_minimal_thinking_and_short_backoffs() -> None:
    """H5 : build_judge_config porte thinking_level='minimal', retry_backoffs=(1.0,)*8 et rpm=25."""
    cfg = build_judge_config("x")
    assert cfg["thinking_level"] == "minimal"
    assert cfg["retry_backoffs"] == (1.0,) * 8
    assert cfg["rpm"] == 25


M3_ANSWERS_SHA256 = "304c8b39d2a2c4c073b658f3be68b2fdd98f575a5e26e5953d680e6e77b962a7"


def test_m3_answers_snapshot_matches_questions() -> None:
    """Les 30 lignes de data/eval/m3-answers.jsonl correspondent aux 30 id M3 et au sha256 figé."""
    answers_path = Path("data/eval/m3-answers.jsonl")
    raw_bytes = answers_path.read_bytes()
    assert hashlib.sha256(raw_bytes).hexdigest() == M3_ANSWERS_SHA256

    questions = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    lines = [
        json.loads(line)
        for line in raw_bytes.decode("utf-8").splitlines()
        if line.strip()
    ]

    assert len(questions) == 30
    assert len(lines) == 30
    assert [q["id"] for q in questions] == [row["qid"] for row in lines]
    for row in lines:
        assert isinstance(row.get("reponse"), str) and row["reponse"].strip()


def test_judge_refuse_reponses_incompletes(tmp_path: Path) -> None:
    """Une question sans réponse lève ValueError avant tout appel et sans écrire notes.jsonl."""
    q_path = tmp_path / "questions.json"
    a_path = tmp_path / "answers.jsonl"
    out_dir = tmp_path / "out"
    q_path.write_text(
        json.dumps(
            [
                {
                    "id": "q01",
                    "question": "Question 1 ?",
                    "type": "single",
                    "needs": [{"page": 10, "anchor": "Ancre 1"}],
                    "answer": "Réponse 1.",
                },
                {
                    "id": "q02",
                    "question": "Question 2 ?",
                    "type": "single",
                    "needs": [{"page": 11, "anchor": "Ancre 2"}],
                    "answer": "Réponse 2.",
                },
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    a_path.write_text(
        json.dumps({"qid": "q01", "reponse": "Réponse agent 1."}, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    calls = 0

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        nonlocal calls
        calls += 1
        return Reponse(200, {}, _gemini_ok_body('{"note": "juste", "justification": "ok"}'))

    with pytest.raises(ValueError, match="q02"):
        run_judge_probe(
            model="gemma-4-26b-a4b-it",
            max_calls=10,
            deadline_seconds=780.0,
            out_dir=out_dir,
            cache_path=tmp_path / "cache.json",
            questions_path=q_path,
            answers_path=a_path,
            send=fake_send,
            env={},
        )

    assert calls == 0
    assert not (out_dir / "notes.jsonl").exists()


def test_judge_m3_lit_fichiers_passes(tmp_path: Path) -> None:
    """run_judge_probe lit les 30 questions/réponses M3 dans l'ordre et écrit summary['questions']."""
    out_dir = tmp_path / "out"
    clk = FakeClock()

    def fake_send(method: str, url: str, body: bytes | None) -> Reponse:
        clk.advance(0.05)
        payload = json.dumps({"note": "juste", "justification": "Conforme."}, ensure_ascii=False)
        return Reponse(200, {}, _gemini_ok_body(payload))

    rc = run_judge_probe(
        model="gemma-4-26b-a4b-it",
        max_calls=50,
        deadline_seconds=780.0,
        out_dir=out_dir,
        cache_path=tmp_path / "cache.json",
        questions_path=Path("data/questions-m3.json"),
        answers_path=Path("data/eval/m3-answers.jsonl"),
        clock=clk,
        sleep=clk.sleep,
        send=fake_send,
        env={},
    )

    assert rc == 0
    expected_ids = [
        q["id"]
        for q in json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    ]
    notes = [
        json.loads(line)
        for line in (out_dir / "notes.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(notes) == 30
    assert [row["qid"] for row in notes] == expected_ids

    summary = json.loads((out_dir / "summary.json").read_text(encoding="utf-8"))
    assert summary["questions"] == "data/questions-m3.json"


def test_cli_judge_probe_defauts_m2() -> None:
    """_parse_args conserve M2 par défaut et accepte --questions/--answers M3."""
    default_args = _parse_args(["--model", "x"])
    assert default_args.questions == DEFAULT_QUESTIONS_PATH
    assert default_args.answers == DEFAULT_ANSWERS_PATH

    m3_args = _parse_args(
        [
            "--model",
            "x",
            "--questions",
            "data/questions-m3.json",
            "--answers",
            "data/eval/m3-answers.jsonl",
        ]
    )
    assert m3_args.questions == Path("data/questions-m3.json")
    assert m3_args.answers == Path("data/eval/m3-answers.jsonl")
