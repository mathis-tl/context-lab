"""Tests unitaires du client LLM, du cache, du rythme RPM et du budget (M2)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agent.config import AGENT_LLM, LLM_RETRY_BACKOFFS
from agent.llm import (
    CachedLLMClient,
    FakeLLM,
    LLMCallError,
    MaxCallsReached,
    check_llm_budget,
    compute_llm_cache_key,
)
from lab.quota_probe import Reponse
from rag.embeddings import DeadlineReached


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


def _ok_body(text: str = '{"requete": "ok"}') -> str:
    return json.dumps(
        {
            "candidates": [{"content": {"parts": [{"text": text}]}}],
            "usageMetadata": {
                "promptTokenCount": 10,
                "candidatesTokenCount": 5,
                "totalTokenCount": 15,
            },
        }
    )


def test_503_puis_200(tmp_path: Path) -> None:
    """Un 503 suivi d'un 200 compte 2 appels et attend 5 s avant le réessai."""
    clk = FakeClock()
    reponses = [
        Reponse(503, {}, '{"error": {"status": "UNAVAILABLE", "message": "high demand"}}'),
        Reponse(200, {}, _ok_body("succès")),
    ]

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        return reponses.pop(0)

    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=mock_send,
    )
    res = client.generate("bonjour")
    assert res.text == "succès"
    assert client.calls_made == 2
    assert clk.sleeps == [5.0]


@pytest.mark.parametrize("code", [500, 502, 504])
def test_500_502_504_reessayes(tmp_path: Path, code: int) -> None:
    """Les erreurs serveur 500, 502 et 504 sont réessayées puis réussissent sur 200."""
    clk = FakeClock()
    reponses = [
        Reponse(code, {}, f"erreur {code}"),
        Reponse(200, {}, _ok_body(f"ok-{code}")),
    ]

    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate(f"prompt-{code}")
    assert res.text == f"ok-{code}"
    assert client.calls_made == 2
    assert clk.sleeps == [5.0]


def test_503_toujours_echec_propre(tmp_path: Path) -> None:
    """H5 : 5 échecs 503 comptent 5 appels, lèvent LLMCallError sans écrire dans le cache."""
    clk = FakeClock()
    cache_path = tmp_path / "llm.json"
    corps_503 = '{"error": {"status": "UNAVAILABLE", "message": "high demand"}}'

    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(503, {}, corps_503),
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    err = exc_info.value
    assert err.status == 503
    assert err.essais == 5
    assert err.classe == "retry_epuise"
    assert "high demand" in err.corps
    assert client.calls_made == 5
    assert clk.sleeps == [5.0, 10.0, 20.0, 40.0]
    assert not cache_path.exists()


@pytest.mark.parametrize("code", [400, 401, 403, 404])
def test_fatales_jamais_reessayees(tmp_path: Path, code: int) -> None:
    """Les codes 400, 401, 403, 404 échouent en 1 tentative, sans attente, classe fatale."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(code, {}, f"fatal {code}"),
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    err = exc_info.value
    assert err.status == code
    assert err.essais == 1
    assert err.classe == "fatale"
    assert client.calls_made == 1
    assert clk.sleeps == []


@pytest.mark.parametrize("code", [418])
def test_code_inconnu_pas_de_reessai(tmp_path: Path, code: int) -> None:
    """Un code HTTP inconnu (418) s'arrête en 1 tentative sans réessai."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(code, {}, "inconnu"),
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    err = exc_info.value
    assert err.status == code
    assert err.essais == 1
    assert err.classe == "inconnue"
    assert client.calls_made == 1
    assert clk.sleeps == []


@pytest.mark.parametrize("code", [503, 429])
def test_retry_after_respecte_sur_503(tmp_path: Path, code: int) -> None:
    """H8 : un en-tête Retry-After numérique est prioritaire sur l'attente fixe (503 et 429)."""
    clk = FakeClock()
    reponses = [
        Reponse(code, {"Retry-After": "12"}, "surcharge"),
        Reponse(200, {}, _ok_body("passé")),
    ]
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate("prompt")
    assert res.text == "passé"
    assert client.calls_made == 2
    assert clk.sleeps == [12.0]


def test_max_calls_atteint_pendant_reessai(tmp_path: Path) -> None:
    """MaxCallsReached est levé en plein réessai si le plafond est atteint."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=2,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(503, {}, "high demand"),
    )
    with pytest.raises(MaxCallsReached):
        client.generate("prompt")

    assert client.calls_made == 2
    assert clk.sleeps == [5.0, 10.0]


def test_corps_tronque_et_cle_masquee(tmp_path: Path) -> None:
    """LLMCallError tronque le corps à 300 caractères et masque toute occurrence de la clé."""
    secret = "SECRET_GEMINI_KEY_XYZ_123"
    long_body = f"prefixe {secret} " + ("x" * 400)
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=5,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(401, {}, long_body),
        env={"GEMINI_API_KEY": secret},
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    err = exc_info.value
    assert secret not in err.corps
    assert "***" in err.corps
    assert len(err.corps) <= 300


def test_retry_after_depasse_echeance_leve_deadline(tmp_path: Path) -> None:
    """Un Retry-After au-delà de l'échéance lève DeadlineReached sans dormir."""
    clk = FakeClock()
    cache_path = tmp_path / "llm.json"
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=10,
        deadline=clk() + 100.0,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(429, {"Retry-After": "3600"}, "quota"),
    )
    with pytest.raises(DeadlineReached):
        client.generate("prompt")

    assert all(s < 100.0 for s in clk.sleeps)
    assert client.calls_made == 1
    assert client.cache == {}
    assert not cache_path.exists()


def test_attente_palier_depasse_echeance_leve_deadline(tmp_path: Path) -> None:
    """Un palier fixe au-delà de l'échéance lève DeadlineReached avant de dormir 5 s."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        deadline=clk() + 3.0,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(503, {}, "surcharge"),
    )
    with pytest.raises(DeadlineReached):
        client.generate("prompt")

    assert clk.sleeps == []
    assert client.calls_made == 1


def test_retry_after_plafonne_sans_echeance(tmp_path: Path) -> None:
    """Sans échéance, un Retry-After de 3600 s est plafonné à 120.0 s puis réussit."""
    clk = FakeClock()
    reponses = [
        Reponse(429, {"Retry-After": "3600"}, "quota"),
        Reponse(200, {}, _ok_body("passé")),
    ]
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate("prompt")
    assert res.text == "passé"
    assert client.calls_made == 2
    assert clk.sleeps == [120.0]


def test_retry_after_sous_echeance_attend(tmp_path: Path) -> None:
    """Un Retry-After de 2 s sous l'échéance attend 2.0 s puis réussit."""
    clk = FakeClock()
    reponses = [
        Reponse(429, {"Retry-After": "2"}, "quota"),
        Reponse(200, {}, _ok_body("ok")),
    ]
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        deadline=clk() + 100.0,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate("prompt")
    assert res.text == "ok"
    assert client.calls_made == 2
    assert clk.sleeps[0] == 2.0


def test_agent_payload_has_no_thinking_config(tmp_path: Path) -> None:
    """H1 : avec AGENT_LLM, le payload n'a pas thinkingConfig et generationConfig reste identique."""
    captured: list[dict[str, object]] = []

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        assert body is not None
        captured.append(json.loads(body.decode("utf-8")))
        return Reponse(200, {}, _ok_body("ok"))

    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=5,
        sleep=lambda _: None,
        send=mock_send,
    )
    client.generate("prompt agent")

    assert len(captured) == 1
    gen_cfg = captured[0]["generationConfig"]
    assert isinstance(gen_cfg, dict)
    assert "thinkingConfig" not in gen_cfg
    assert set(gen_cfg.keys()) == {"temperature", "maxOutputTokens"}


def test_agent_cache_key_unchanged_without_thinking(tmp_path: Path) -> None:
    """H2 : pour AGENT_LLM sans thinking_level, la clé de cache M2 est inchangée."""
    prompt = "prompt fixe M2"
    cache_path = tmp_path / "llm.json"
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=cache_path,
        max_calls=5,
        sleep=lambda _: None,
        send=lambda m, u, b: Reponse(200, {}, _ok_body("ok")),
    )
    client.generate(prompt)

    expected_key = compute_llm_cache_key(
        "gemini",
        AGENT_LLM["model"],
        {"temperature": 0.0, "max_output_tokens": 1024},
        prompt,
    )
    cache_data = json.loads(cache_path.read_text(encoding="utf-8"))
    assert list(cache_data.keys()) == [expected_key]


def test_thinking_level_in_payload_and_cache_key(tmp_path: Path) -> None:
    """H3 : thinking_level='minimal' est envoyé dans le payload et isole la clé de cache."""
    prompt = "même prompt"
    captured: list[dict[str, object]] = []

    def mock_send(method: str, url: str, body: bytes | None) -> Reponse:
        assert body is not None
        captured.append(json.loads(body.decode("utf-8")))
        return Reponse(200, {}, _ok_body("ok"))

    cfg_without = dict(AGENT_LLM)
    cfg_with = {**AGENT_LLM, "thinking_level": "minimal"}

    cache_without = tmp_path / "without.json"
    cache_with = tmp_path / "with.json"

    c1 = CachedLLMClient(
        config=cfg_without,
        cache_path=cache_without,
        max_calls=5,
        sleep=lambda _: None,
        send=mock_send,
    )
    c2 = CachedLLMClient(
        config=cfg_with,
        cache_path=cache_with,
        max_calls=5,
        sleep=lambda _: None,
        send=mock_send,
    )
    c1.generate(prompt)
    c2.generate(prompt)

    assert len(captured) == 2
    gen_cfg = captured[1]["generationConfig"]
    assert isinstance(gen_cfg, dict)
    assert gen_cfg["thinkingConfig"] == {"thinkingLevel": "minimal"}

    key1 = next(iter(json.loads(cache_without.read_text(encoding="utf-8")).keys()))
    key2 = next(iter(json.loads(cache_with.read_text(encoding="utf-8")).keys()))
    assert key1 != key2


def test_custom_retry_backoffs_used(tmp_path: Path) -> None:
    """H4 : retry_backoffs=(1.0, 1.0) contrôle les attentes et le nombre de tentatives."""
    clk1 = FakeClock()
    cfg = {**AGENT_LLM, "rpm": 10000, "retry_backoffs": (1.0, 1.0)}
    reponses = [
        Reponse(503, {}, "surcharge 1"),
        Reponse(503, {}, "surcharge 2"),
        Reponse(200, {}, _ok_body("succès")),
    ]
    c1 = CachedLLMClient(
        config=cfg,
        cache_path=tmp_path / "llm1.json",
        max_calls=10,
        clock=clk1,
        sleep=clk1.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = c1.generate("prompt")
    assert res.text == "succès"
    assert c1.calls_made == 3
    assert clk1.sleeps == [1.0, 1.0]

    clk2 = FakeClock()
    c2 = CachedLLMClient(
        config=cfg,
        cache_path=tmp_path / "llm2.json",
        max_calls=10,
        clock=clk2,
        sleep=clk2.sleep,
        send=lambda m, u, b: Reponse(503, {}, "toujours 503"),
    )
    with pytest.raises(LLMCallError) as exc_info:
        c2.generate("prompt")

    assert exc_info.value.classe == "retry_epuise"
    assert exc_info.value.essais == 3
    assert clk2.sleeps == [1.0, 1.0]


def test_default_retry_backoffs_unchanged(tmp_path: Path) -> None:
    """H4 : sans retry_backoffs, les attentes et tentatives suivent LLM_RETRY_BACKOFFS."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(503, {}, "toujours 503"),
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    assert exc_info.value.classe == "retry_epuise"
    assert exc_info.value.essais == len(LLM_RETRY_BACKOFFS) + 1
    assert clk.sleeps == list(LLM_RETRY_BACKOFFS)


def test_statut0_puis_200(tmp_path: Path) -> None:
    """Un statut 0 suivi de 200 réussit en 2 appels après le 1er palier d'attente."""
    clk = FakeClock()
    reponses = [
        Reponse(0, {}, "timeout réseau"),
        Reponse(200, {}, _ok_body("succès")),
    ]
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate("prompt")
    assert res.text == "succès"
    assert client.calls_made == 2
    assert clk.sleeps == [LLM_RETRY_BACKOFFS[0]]


def test_statut0_plafonne(tmp_path: Path) -> None:
    """Des statuts 0 répétés s'arrêtent au 3e essai (classe retry_epuise) sans écrire au cache."""
    clk = FakeClock()
    cache_path = tmp_path / "llm.json"
    cfg = {**AGENT_LLM, "retry_backoffs": [1.0] * 8}
    client = CachedLLMClient(
        config=cfg,
        cache_path=cache_path,
        max_calls=20,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(0, {}, "timeout"),
    )
    with pytest.raises(LLMCallError) as exc_info:
        client.generate("prompt")

    err = exc_info.value
    assert err.classe == "retry_epuise"
    assert err.status == 0
    assert err.essais == 3
    assert client.calls_made == 3
    assert not cache_path.exists()


def test_statut0_et_503_compteurs(tmp_path: Path) -> None:
    """Les compteurs de réessais statut 0 et HTTP 503 sont indépendants (0, 503, 0, 200)."""
    clk = FakeClock()
    cfg = {**AGENT_LLM, "retry_backoffs": [1.0] * 8}
    reponses = [
        Reponse(0, {}, "timeout 1"),
        Reponse(503, {}, "surcharge"),
        Reponse(0, {}, "timeout 2"),
        Reponse(200, {}, _ok_body("passé")),
    ]
    client = CachedLLMClient(
        config=cfg,
        cache_path=tmp_path / "llm.json",
        max_calls=20,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: reponses.pop(0),
    )
    res = client.generate("prompt")
    assert res.text == "passé"
    assert client.calls_made == 4


def test_statut0_attente_depasse_echeance(tmp_path: Path) -> None:
    """Un statut 0 dont l'attente dépasse l'échéance lève DeadlineReached sans dormir."""
    clk = FakeClock()
    client = CachedLLMClient(
        config=AGENT_LLM,
        cache_path=tmp_path / "llm.json",
        max_calls=10,
        deadline=clk() + 3.0,
        clock=clk,
        sleep=clk.sleep,
        send=lambda m, u, b: Reponse(0, {}, "timeout"),
    )
    with pytest.raises(DeadlineReached):
        client.generate("prompt")

    assert clk.sleeps == []
