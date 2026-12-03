"""Tests réels sur Gemini 3.1 Flash Lite (exécutés uniquement avec REAL_LLM_TESTS=1)."""

from __future__ import annotations

import json
import os
from pathlib import Path

import pytest

if os.environ.get("REAL_LLM_TESTS") != "1":
    pytest.skip("REAL_LLM_TESTS != '1' : tests LLM réel ignorés.", allow_module_level=True)

import fastembed  # noqa: F401

from agent.run import run_agent

if not os.environ.get("GEMINI_API_KEY"):
    pytest.fail("REAL_LLM_TESTS=1 mais GEMINI_API_KEY est absent de l'environnement.")


@pytest.fixture(scope="module")
def real_agent_run(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """Exécute l'agent réel sur 3 questions (15 appels max) et collecte les traces."""
    work = tmp_path_factory.mktemp("real_agent")
    out_dir = work / "out"
    rc = run_agent(
        questions_path=Path("data/questions.json"),
        out_dir=out_dir,
        variant="fixed-1600",
        max_calls=15,
        deadline_seconds=300.0,
        limit=3,
        use_fake_embedder=False,
        cache_path=work / "llm.json",
        vector_cache_path=work / "vectors.json",
        index_dir=work / "index",
        env=os.environ,
    )
    traces = [
        json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((out_dir / "traces").glob("*.json"))
    ]
    return {"rc": rc, "out_dir": out_dir, "traces": traces}


def test_real_agent_usage_present(real_agent_run: dict) -> None:
    """H2 : tout appel réel à gemini-3.1-flash-lite renvoie prompt_tokens > 0."""
    assert real_agent_run["rc"] == 0
    real_traces = [t for t in real_agent_run["traces"] if not t["from_cache"]]
    assert len(real_traces) > 0
    for tr in real_traces:
        assert tr["usage"] is not None
        assert tr["usage"]["prompt_tokens"] > 0


def test_real_agent_json_rate(real_agent_run: dict) -> None:
    """H3 : mesure et rapporte le taux d'analyse JSON sur les appels réels (non exigé)."""
    traces = real_agent_run["traces"]
    assert len(traces) > 0
    ok_count = sum(1 for t in traces if not t["parse_error"])
    rate = ok_count / len(traces)
    print(f"Taux d'analyse JSON réel : {ok_count}/{len(traces)} ({rate:.1%})")
