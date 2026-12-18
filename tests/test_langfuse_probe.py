"""Tests unitaires pour la sonde Langfuse (sans réseau ni paquet langfuse)."""

from __future__ import annotations

import json
import tomllib
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace

import pytest

from lab.langfuse_probe import (
    charger_trace_agent,
    envoyer_trace,
    verifier_relecture,
)


class _FakeObservation:
    """Fausse observation Langfuse enregistrant les appels."""

    def __init__(self, trace_id: str, kwargs: dict) -> None:
        self.trace_id = trace_id
        self.kwargs = kwargs
        self.calls: list[tuple[str, dict]] = []
        self.ended = False

    def score_trace(self, **kwargs) -> None:
        """Enregistre un appel à score_trace."""
        self.calls.append(("score_trace", kwargs))

    def set_trace_as_public(self) -> None:
        """Enregistre un appel à set_trace_as_public."""
        self.calls.append(("set_trace_as_public", {}))

    def end(self) -> None:
        """Enregistre la fin de l'observation."""
        self.ended = True
        self.calls.append(("end", {}))


class _FakeEndpoint:
    """Faux endpoint API retournant une séquence de réponses."""

    def __init__(self, responses: list[list[object]]) -> None:
        self._responses = list(responses)
        self.calls = 0

    def get_many(self, **_kwargs) -> SimpleNamespace:
        """Retourne la réponse suivante dans la séquence."""
        idx = min(self.calls, len(self._responses) - 1)
        self.calls += 1
        return SimpleNamespace(data=self._responses[idx])


class _FakeClient:
    """Faux client Langfuse enregistrant les attributs, observations et relectures."""

    def __init__(
        self,
        obs_responses: list[list[object]] | None = None,
        score_responses: list[list[object]] | None = None,
    ) -> None:
        self.propagated: list[dict] = []
        self.observations: list[_FakeObservation] = []
        self.api = SimpleNamespace(
            observations=_FakeEndpoint(obs_responses or [[]]),
            scores=_FakeEndpoint(score_responses or [[]]),
        )

    @contextmanager
    def propagate_attributes(self, **kwargs):
        """Enregistre les attributs propagés sur la trace."""
        self.propagated.append(kwargs)
        yield

    def start_observation(self, **kwargs) -> _FakeObservation:
        """Crée et enregistre une fausse observation."""
        obs = _FakeObservation(trace_id="trace-fake-001", kwargs=kwargs)
        self.observations.append(obs)
        return obs

    def get_trace_url(self, *, trace_id: str) -> str:
        """Retourne une URL publique fictive."""
        return f"https://cloud.langfuse.com/trace/{trace_id}"


def test_langfuse_probe_construit_trace() -> None:
    """Vérifie la construction complète d'une trace Langfuse depuis une trace d'agent."""
    trace = charger_trace_agent(Path("tests/fixtures/m3-traces-mini/m09-5.json"))
    client = _FakeClient()

    trace_id = envoyer_trace(client, trace, note="faux", run_id="47571741110")

    assert trace_id == "trace-fake-001"
    assert len(client.propagated) == 1
    prop = client.propagated[0]
    assert prop["trace_name"] == "context-lab m09"
    assert prop["tags"] == ["sonde", "m6-lf0"]
    assert prop["metadata"] == {"run_agent": "47571741110"}

    assert len(client.observations) == 1
    obs = client.observations[0]
    assert obs.kwargs["as_type"] == "generation"
    assert obs.kwargs["name"] == trace["node"]
    assert obs.kwargs["input"] == trace["prompt"]
    assert obs.kwargs["output"] == trace["response"]
    assert obs.kwargs["model"] == "gemini-3.5-flash-lite"
    assert obs.kwargs["usage_details"] == {
        "input": trace["usage"]["prompt_tokens"],
        "output": trace["usage"]["output_tokens"],
    }
    assert obs.kwargs["metadata"] == {
        "from_cache": trace["from_cache"],
        "segments": len(trace["segments"]),
    }

    call_names = [name for name, _ in obs.calls]
    assert call_names == ["score_trace", "set_trace_as_public", "end"]
    score_kwargs = obs.calls[0][1]
    assert score_kwargs["name"] == "juge"
    assert score_kwargs["value"] == "faux"
    assert score_kwargs["data_type"] == "CATEGORICAL"
    assert score_kwargs["comment"] == "gemma-4-26b-a4b-it"
    assert obs.ended is True


def test_langfuse_probe_relecture_reessaie() -> None:
    """Vérifie que la relecture réessaie jusqu'à trouver 1 observation et 1 score."""
    obs_item = SimpleNamespace(
        trace_id="trace-123",
        usage={"input": 4677, "output": 66},
    )
    score_item = SimpleNamespace(trace_id="trace-123", name="juge", value="faux")
    client = _FakeClient(
        obs_responses=[[], [], [obs_item]],
        score_responses=[[], [], [score_item]],
    )
    pauses: list[float] = []

    res = verifier_relecture(
        client,
        trace_id="trace-123",
        essais=12,
        pause_s=10,
        sleep=pauses.append,
    )

    assert res["essais"] == 3
    assert len(pauses) == 2
    assert pauses == [10, 10]
    assert res["observations"] == 1
    assert res["scores"] == 1
    assert res["usage"] == {"input": 4677, "output": 66}
    assert res["public_url"] == "https://cloud.langfuse.com/trace/trace-123"


def test_langfuse_probe_trace_invalide(tmp_path: Path) -> None:
    """Vérifie qu'une trace sans champ prompt lève une ValueError."""
    bad_trace = tmp_path / "bad.json"
    bad_trace.write_text(
        json.dumps({"qid": "m09", "node": "repondre", "response": "ok"}),
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        charger_trace_agent(bad_trace)


def test_obs_hors_sync_local() -> None:
    """Vérifie que langfuse==5.3.0 est uniquement dans le groupe obs de pyproject.toml."""
    data = tomllib.loads(Path("pyproject.toml").read_text(encoding="utf-8"))
    deps = data["project"]["dependencies"]
    assert all("langfuse" not in dep for dep in deps)

    groups = data["dependency-groups"]
    assert "obs" in groups
    assert groups["obs"] == ["langfuse==5.3.0"]

    for group_name, group_deps in groups.items():
        if group_name != "obs":
            assert all("langfuse" not in dep for dep in group_deps)
