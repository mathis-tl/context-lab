"""Tests unitaires pour l'exportateur Langfuse M6-LF1 (sans réseau ni paquet langfuse)."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from contextlib import contextmanager
from pathlib import Path

import pytest

from agent.config import AGENT_LLM
from lab.langfuse_export import (
    RUNS,
    exporter_question,
    indexer_tokens,
    main,
    plan_unites,
    preparer_run,
)

FIXTURE_TRACES = Path("tests/fixtures/m3-traces-mini")


class _FakeObservation:
    """Fausse observation Langfuse (racine agent ou génération) enregistrant les appels."""

    def __init__(self, kwargs: dict) -> None:
        self.kwargs = kwargs
        self.enfants: list[_FakeObservation] = []
        self.calls: list[tuple[str, dict]] = []
        self.ended = False

    def start_observation(self, **kwargs) -> _FakeObservation:
        """Crée et enregistre une observation enfant."""
        enfant = _FakeObservation(kwargs)
        self.enfants.append(enfant)
        return enfant

    def score_trace(self, **kwargs) -> None:
        """Enregistre un appel à score_trace."""
        self.calls.append(("score_trace", kwargs))

    def set_trace_as_public(self) -> None:
        """Enregistre un appel à set_trace_as_public."""
        self.calls.append(("set_trace_as_public", {}))

    def end(self) -> None:
        """Enregistre la fermeture de l'observation."""
        self.ended = True
        self.calls.append(("end", {}))


class _FakeClient:
    """Faux client Langfuse enregistrant les attributs propagés, racines et générations."""

    def __init__(self) -> None:
        self.propagated: list[dict] = []
        self.racines: list[_FakeObservation] = []

    def create_trace_id(self, *, seed: str) -> str:
        """Génère un identifiant déterministe à partir de seed."""
        return hashlib.sha256(seed.encode("utf-8")).hexdigest()[:32]

    @contextmanager
    def propagate_attributes(self, **kwargs):
        """Enregistre les attributs propagés sur la trace."""
        self.propagated.append(kwargs)
        yield

    @contextmanager
    def start_as_current_observation(self, **kwargs):
        """Ouvre une fausse observation racine et la ferme en sortie de contexte."""
        racine = _FakeObservation(kwargs)
        self.racines.append(racine)
        try:
            yield racine
        finally:
            racine.end()

    def get_trace_url(self, *, trace_id: str) -> str:
        """Retourne une URL publique fictive."""
        return f"https://cloud.langfuse.com/trace/{trace_id}"


def _ecrire_run_synthetique(
    racine: Path,
    run_id: str,
    artefact: str,
    *,
    imbrique: bool = True,
) -> tuple[Path, Path]:
    """Crée un mini run complet dans tmp_path à partir des fixtures m09-1..m09-5."""
    dossier = racine / run_id / artefact if imbrique else racine / run_id
    traces_dir = dossier / "traces"
    traces_dir.mkdir(parents=True, exist_ok=True)
    for i in range(1, 6):
        shutil.copy2(FIXTURE_TRACES / f"m09-{i}.json", traces_dir / f"m09-{i}.json")

    answers_path = dossier / "answers.jsonl"
    answers_path.write_text(
        json.dumps(
            {
                "qid": "m09",
                "reponse": "Réponse synthétique.",
                "sources": ["p. 42"],
                "n_appels": 5,
                "usage": {"prompt_tokens": 100, "output_tokens": 10, "total": 110},
                "trace_ids": ["m09-1", "m09-2", "m09-3", "m09-4", "m09-5"],
                "contexte_couvre_ancres": True,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    notes_path = racine / f"notes-{run_id}.jsonl"
    notes_path.write_text(
        json.dumps(
            {
                "qid": "m09",
                "note": "juste",
                "justification": "Bonne réponse synthétique.",
                "texte_brut": "juste",
                "from_cache": False,
            },
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )
    return dossier, notes_path


def test_export_prepare_fixture(tmp_path: Path) -> None:
    """Vérifie l'ordre des appels et la reprise des tokens d'une trace en cache."""
    dossier_ref, _ = _ecrire_run_synthetique(tmp_path, "run-ref", "art-ref")
    dossier_cache, notes_cache = _ecrire_run_synthetique(tmp_path, "run-cache", "art-cache")

    # Remplace m09-3 dans run-cache par une trace en cache (usage: null) mais même prompt.
    trace_3_path = dossier_cache / "traces" / "m09-3.json"
    trace_3 = json.loads(trace_3_path.read_text(encoding="utf-8"))
    orig_usage = dict(trace_3["usage"])
    trace_3["usage"] = None
    trace_3["from_cache"] = True
    trace_3_path.write_text(json.dumps(trace_3, ensure_ascii=False), encoding="utf-8")

    # Ordre inversé volontaire dans trace_ids pour prouver qu'on respecte answers.jsonl.
    answers_path = dossier_cache / "answers.jsonl"
    ans = json.loads(answers_path.read_text(encoding="utf-8").strip())
    ans["trace_ids"] = ["m09-5", "m09-3", "m09-1", "m09-2", "m09-4"]
    answers_path.write_text(json.dumps(ans, ensure_ascii=False) + "\n", encoding="utf-8")

    index = indexer_tokens([dossier_ref, dossier_cache])
    entrees = preparer_run(dossier_cache, "fusion", "run-cache", notes_cache, index)

    assert len(entrees) == 1
    entree = entrees[0]
    assert entree["qid"] == "m09"
    assert entree["note"] == "juste"
    assert entree["justification"] == "Bonne réponse synthétique."
    assert len(entree["appels"]) == 5

    # Vérifie que l'ordre suit trace_ids (m09-5 d'abord, m09-3 en 2e position).
    trace_5 = json.loads((FIXTURE_TRACES / "m09-5.json").read_text(encoding="utf-8"))
    assert entree["appels"][0]["prompt"] == trace_5["prompt"]
    assert entree["appels"][0]["tokens_repris"] is False

    appel_cache = entree["appels"][1]
    assert appel_cache["prompt"] == trace_3["prompt"]
    assert appel_cache["from_cache"] is True
    assert appel_cache["tokens_repris"] is True
    assert appel_cache["prompt_tokens"] == orig_usage["prompt_tokens"]
    assert appel_cache["output_tokens"] == orig_usage["output_tokens"]


def test_export_refuse_origine_absente(tmp_path: Path) -> None:
    """Vérifie qu'une trace en cache sans origine dans l'index lève ValueError."""
    dossier, notes_path = _ecrire_run_synthetique(tmp_path, "run-1", "art-1")
    trace_1_path = dossier / "traces" / "m09-1.json"
    trace_1 = json.loads(trace_1_path.read_text(encoding="utf-8"))
    trace_1["prompt"] = "Prompt inconnu jamais vu ailleurs"
    trace_1["usage"] = None
    trace_1["from_cache"] = True
    trace_1_path.write_text(json.dumps(trace_1, ensure_ascii=False), encoding="utf-8")

    index = indexer_tokens([dossier])
    with pytest.raises(ValueError, match="origine"):
        preparer_run(dossier, "aucune", "run-1", notes_path, index)


def test_export_refuse_conflit_tokens(tmp_path: Path) -> None:
    """Vérifie qu'un même couple (prompt, réponse) avec des tokens différents lève ValueError."""
    d1, _ = _ecrire_run_synthetique(tmp_path, "run-1", "art-1")
    d2, _ = _ecrire_run_synthetique(tmp_path, "run-2", "art-2")

    t2_path = d2 / "traces" / "m09-1.json"
    t2 = json.loads(t2_path.read_text(encoding="utf-8"))
    t2["usage"]["prompt_tokens"] += 1
    t2_path.write_text(json.dumps(t2, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(ValueError, match="[Cc]onflit"):
        indexer_tokens([d1, d2])


def test_export_meme_prompt_reponses_differentes(tmp_path: Path) -> None:
    """Vérifie que même prompt + réponses différentes n'engendre aucun conflit et résout chaque cache."""
    d_orig_a, _ = _ecrire_run_synthetique(tmp_path, "orig-a", "art-a")
    d_orig_b, _ = _ecrire_run_synthetique(tmp_path, "orig-b", "art-b")
    d_cache_a, notes_a = _ecrire_run_synthetique(tmp_path, "cache-a", "art-ca")
    d_cache_b, notes_b = _ecrire_run_synthetique(tmp_path, "cache-b", "art-cb")

    for dossier, reponse, out_tok, en_cache in [
        (d_orig_a, "Réponse A", 11, False),
        (d_orig_b, "Réponse B", 29, False),
        (d_cache_a, "Réponse A", None, True),
        (d_cache_b, "Réponse B", None, True),
    ]:
        t_path = dossier / "traces" / "m09-1.json"
        trace = json.loads(t_path.read_text(encoding="utf-8"))
        trace["prompt"] = "Prompt partagé entre runs"
        trace["response"] = reponse
        trace["from_cache"] = en_cache
        trace["usage"] = None if en_cache else {"prompt_tokens": 120, "output_tokens": out_tok}
        t_path.write_text(json.dumps(trace, ensure_ascii=False), encoding="utf-8")

    index = indexer_tokens([d_orig_a, d_orig_b, d_cache_a, d_cache_b])
    entrees_a = preparer_run(d_cache_a, "aucune", "cache-a", notes_a, index)
    entrees_b = preparer_run(d_cache_b, "fusion", "cache-b", notes_b, index)

    appel_a = entrees_a[0]["appels"][0]
    appel_b = entrees_b[0]["appels"][0]
    assert appel_a["tokens_repris"] is True
    assert appel_a["prompt_tokens"] == 120
    assert appel_a["output_tokens"] == 11
    assert appel_b["tokens_repris"] is True
    assert appel_b["prompt_tokens"] == 120
    assert appel_b["output_tokens"] == 29


def test_export_question_fakeclient() -> None:
    """Vérifie racine agent, générations fermées, score, visibilité et trace_id déterministe."""
    entree = {
        "qid": "m09",
        "question": "Question M3 test ?",
        "reponse": "Réponse test",
        "sources": ["p. 10"],
        "contexte_couvre_ancres": False,
        "note": "partiel",
        "justification": "Manque une source.",
        "appels": [
            {
                "node": "planifier",
                "prompt": "p1",
                "response": "r1",
                "prompt_tokens": 100,
                "output_tokens": 20,
                "from_cache": False,
                "tokens_repris": False,
            },
            {
                "node": "repondre",
                "prompt": "p2",
                "response": "r2",
                "prompt_tokens": 250,
                "output_tokens": 45,
                "from_cache": True,
                "tokens_repris": True,
            },
        ],
    }

    client1 = _FakeClient()
    tid1 = exporter_question(client1, entree, "fusion-2", "49840083262")
    client2 = _FakeClient()
    tid2 = exporter_question(client2, entree, "fusion-2", "49840083262")
    assert tid1 == tid2

    assert len(client1.propagated) == 1
    prop = client1.propagated[0]
    assert prop["trace_name"] == "fusion-2 m09"
    assert prop["session_id"] == "fusion-2-49840083262"
    assert prop["tags"] == ["m6-lf1", "fusion-2", "run-49840083262"]
    assert prop["metadata"]["run"] == "49840083262"
    assert prop["metadata"]["politique"] == "fusion-2"

    assert len(client1.racines) == 1
    racine = client1.racines[0]
    assert racine.kwargs["as_type"] == "agent"
    assert racine.kwargs["name"] == "agent"
    assert racine.kwargs["trace_context"] == {"trace_id": tid1}
    assert racine.kwargs["input"] == "Question M3 test ?"
    assert racine.kwargs["output"] == {"reponse": "Réponse test", "sources": ["p. 10"]}
    assert racine.ended is True

    assert len(racine.enfants) == 2
    for appel, gen in zip(entree["appels"], racine.enfants, strict=True):
        assert gen.kwargs["as_type"] == "generation"
        assert gen.kwargs["name"] == appel["node"]
        assert gen.kwargs["model"] == AGENT_LLM["model"]
        assert gen.kwargs["input"] == appel["prompt"]
        assert gen.kwargs["output"] == appel["response"]
        assert gen.kwargs["usage_details"] == {
            "input": appel["prompt_tokens"],
            "output": appel["output_tokens"],
        }
        assert gen.kwargs["metadata"] == {
            "from_cache": appel["from_cache"],
            "tokens_repris": appel["tokens_repris"],
        }
        assert gen.ended is True

    call_names = [nom for nom, _ in racine.calls]
    assert "score_trace" in call_names
    assert "set_trace_as_public" in call_names
    score_kwargs = dict(racine.calls)["score_trace"]
    assert score_kwargs == {
        "name": "juge",
        "value": "partiel",
        "data_type": "CATEGORICAL",
        "comment": "Manque une source.",
    }


def test_export_plan_unites() -> None:
    """Vérifie le calcul des unités (traces + racines + appels + scores) et tokens par run."""
    runs_prepares = {
        "run-a": [
            {"qid": "m01", "appels": [{"prompt_tokens": 100}, {"prompt_tokens": 200}]},
            {"qid": "m02", "appels": [{"prompt_tokens": 50}]},
        ],
        "run-b": [
            {"qid": "m01", "appels": [{"prompt_tokens": 80}, {"prompt_tokens": 20}]},
        ],
    }

    plan = plan_unites(runs_prepares)

    assert plan["traces"] == 3
    assert plan["racines"] == 3
    assert plan["appels"] == 5
    assert plan["scores"] == 3
    assert plan["total"] == 3 + 3 + 5 + 3
    assert plan["prompt_tokens_par_run"] == {"run-a": 350, "run-b": 100}


def test_export_sans_envoyer_aucun_import(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie que main() sans --envoyer affiche le plan sans jamais importer langfuse."""
    artefacts_dir = tmp_path / "artefacts"
    fake_runs = []
    for idx, run_meta in enumerate(RUNS):
        dossier, notes_path = _ecrire_run_synthetique(
            artefacts_dir,
            run_meta["run"],
            run_meta["artefact"],
            imbrique=(idx % 2 == 0),
        )
        fake_runs.append(
            {
                "run": run_meta["run"],
                "politique": run_meta["politique"],
                "artefact": run_meta["artefact"],
                "notes": str(notes_path),
            }
        )
        assert dossier.is_dir()

    import lab.langfuse_export as mod

    monkeypatch.setattr(mod, "RUNS", fake_runs)
    sys.modules.pop("langfuse", None)

    main(["--artefacts", str(artefacts_dir)])

    assert "langfuse" not in sys.modules


def test_export_totaux_reels() -> None:
    """Vérifie les 5 artefacts téléchargés et les totaux exacts de H2 et H6 (Actions)."""
    export_dir = os.environ.get("LANGFUSE_EXPORT_DIR")
    if not export_dir:
        pytest.skip("LANGFUSE_EXPORT_DIR absent")

    from lab.langfuse_export import preparer_tous_runs

    runs_prepares = preparer_tous_runs(Path(export_dir))
    assert len(runs_prepares) == 5
    for run_id, entrees in runs_prepares.items():
        assert len(entrees) == 30, f"Attendu 30 questions pour {run_id}, trouvé {len(entrees)}"

    plan = plan_unites(runs_prepares)
    assert plan["traces"] == 150
    assert plan["racines"] == 150
    assert plan["appels"] == 507
    assert plan["scores"] == 150
    assert plan["total"] == 957
    assert plan["prompt_tokens_par_run"] == {
        "48791250354": 272813,
        "48514512376": 234699,
        "49628970257": 274025,
        "49625494974": 154202,
        "49840083262": 208083,
    }
