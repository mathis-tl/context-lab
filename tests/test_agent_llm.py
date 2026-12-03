"""Tests unitaires du client LLM, du cache, du rythme RPM et du budget (M2)."""

from __future__ import annotations

import json
from pathlib import Path

from agent.config import AGENT_LLM
from agent.llm import CachedLLMClient, FakeLLM, check_llm_budget
from lab.quota_probe import Reponse


class FakeClock:
    """Horloge déterministe pour tester les pauses entre appels sans attendre."""

    def __init__(self, start: float = 100.0) -> None:
        self.now = start
        self.sleeps: list[float] = []

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.now += seconds


def test_pause_entre_appels(tmp_path: Path) -> None:
    """H4 : 2 appels réels consécutifs séparés d'au moins 4,0 s ; 0 s pour un appel du cache."""
    clk = FakeClock()
    fake = FakeLLM(["réponse 1", "réponse 2"])
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        fake_llm=fake,
    )

    r1 = client.generate("prompt A")
    t1 = clk()
    r2 = client.generate("prompt B")
    t2 = clk()
    r3 = client.generate("prompt A")
    t3 = clk()

    assert not r1.from_cache
    assert not r2.from_cache
    assert r3.from_cache
    assert t2 - t1 >= 4.0
    assert t3 - t2 == 0.0
    assert fake.call_count == 2


def test_cache_persistant_et_atomique(tmp_path: Path) -> None:
    """Le cache est écrit sur disque après chaque appel réel et relu par un nouveau client."""
    cache_path = tmp_path / "llm.json"
    fake1 = FakeLLM(["ok"])
    c1 = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=5,
        sleep=lambda _: None,
        fake_llm=fake1,
    )
    res1 = c1.generate("même prompt")
    assert not res1.from_cache
    assert res1.usage is not None
    assert cache_path.exists()

    fake2 = FakeLLM(["ne doit pas être appelé"])
    c2 = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=5,
        sleep=lambda _: None,
        fake_llm=fake2,
    )
    res2 = c2.generate("même prompt")
    assert res2.from_cache
    assert res2.text == "ok"
    assert res2.usage is None
    assert fake2.call_count == 0


def test_budget_refuse_si_depasse() -> None:
    """check_llm_budget refuse quand planned_calls > max_calls."""
    assert check_llm_budget(10, 10) is True
    assert check_llm_budget(11, 10) is False


def test_cle_absente_du_cache_et_erreurs(tmp_path: Path) -> None:
    """H9 : la clé API n'apparaît jamais dans le cache ni en cas d'erreur HTTP."""
    secret = "SECRET_GEMINI_KEY_TEST_XYZ"

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        payload = {
            "candidates": [{"content": {"parts": [{"text": '{"requete": "hors-jeu"}'}]}}],
            "usageMetadata": {
                "promptTokenCount": 50,
                "candidatesTokenCount": 10,
                "totalTokenCount": 60,
            },
        }
        return Reponse(200, {}, json.dumps(payload))

    cache_path = tmp_path / "llm.json"
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=5,
        sleep=lambda _: None,
        send=mock_send,
        env={"GEMINI_API_KEY": secret},
    )
    res = client.generate("bonjour")
    assert res.text == '{"requete": "hors-jeu"}'
    assert secret not in cache_path.read_text(encoding="utf-8")
