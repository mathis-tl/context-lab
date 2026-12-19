"""Tests pour la brique données du site M6-D1 (lab/build_results.py et data/site/results.json)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from lab.langfuse_export import RUNS
from tests.test_langfuse_export import _ecrire_run_synthetique

RESULTS_PATH = Path("data/site/results.json")
M4_PATH = Path("data/eval/m4-chunk-importance.json")


def _charger_results() -> dict:
    """Charge le fichier data/site/results.json versionné."""
    assert RESULTS_PATH.is_file(), f"Fichier absent : {RESULTS_PATH}"
    return json.loads(RESULTS_PATH.read_text(encoding="utf-8"))


def _creer_fixture_complete(tmp_path: Path) -> tuple[Path, Path, Path, list[dict[str, str]]]:
    """Crée 5 mini-runs, un summary.json et un m4-chunk-importance.json synthétiques."""
    artefacts_dir = tmp_path / "artefacts"
    fake_runs: list[dict[str, str]] = []
    traces_summary: dict[str, dict[str, dict[str, str]]] = {}

    for idx, run_meta in enumerate(RUNS):
        run_id = run_meta["run"]
        politique = run_meta["politique"]
        artefact = run_meta["artefact"]
        _, notes_path = _ecrire_run_synthetique(
            artefacts_dir,
            run_id,
            artefact,
            imbrique=(idx % 2 == 0),
        )
        fake_runs.append(
            {
                "run": run_id,
                "politique": politique,
                "artefact": artefact,
                "notes": str(notes_path),
            }
        )
        trace_id = f"{run_id}-m09"
        traces_summary[run_id] = {
            "m09": {
                "politique": politique,
                "trace_id": trace_id,
                "url": f"https://cloud.langfuse.com/project/test/traces/{trace_id}",
            }
        }

    summary_path = tmp_path / "summary.json"
    summary_path.write_text(
        json.dumps({"envoye": True, "plan": {}, "traces": traces_summary}, ensure_ascii=False),
        encoding="utf-8",
    )

    m4_path = tmp_path / "m4-chunk-importance.json"
    m4_path.write_text(
        json.dumps(
            {
                "questions": {
                    "m09": {
                        "stable": True,
                        "chunks": [
                            {"chunk_id": "c1", "statut": "utile", "tokens": 100},
                            {"chunk_id": "c2", "statut": "neutre", "tokens": 200},
                        ],
                    },
                    "m01": {
                        "stable": False,
                        "chunks": [
                            {"chunk_id": "c3", "statut": "non_concluant", "tokens": 300},
                        ],
                    },
                }
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return artefacts_dir, summary_path, m4_path, fake_runs


def test_results_paires_chiffres_figes() -> None:
    """Vérifie H1 : les 3 paires et les 5 totaux de prompt_tokens de results.json."""
    data = _charger_results()

    runs_by_id = {r["run"]: r for r in data["runs"]}
    assert [r["run"] for r in data["runs"]] == [r["run"] for r in RUNS]
    assert runs_by_id["48791250354"]["tokens_prompt"] == 272813
    assert runs_by_id["48514512376"]["tokens_prompt"] == 234699
    assert runs_by_id["49628970257"]["tokens_prompt"] == 274025
    assert runs_by_id["49625494974"]["tokens_prompt"] == 154202
    assert runs_by_id["49840083262"]["tokens_prompt"] == 208083

    paires = {p["politique"]: p for p in data["paires"]}
    assert list(paires.keys()) == ["evaluer-m5", "fusion", "fusion-2"]

    assert paires["evaluer-m5"]["run"] == "48514512376"
    assert paires["evaluer-m5"]["reference"] == "48791250354"
    assert paires["evaluer-m5"]["delta_tokens_pct"] == -14.0
    assert paires["evaluer-m5"]["notes_identiques"] == 28
    assert paires["evaluer-m5"]["note_moyenne"] == 0.667
    assert paires["evaluer-m5"]["note_moyenne_reference"] == 0.7

    assert paires["fusion"]["run"] == "49625494974"
    assert paires["fusion"]["reference"] == "49628970257"
    assert paires["fusion"]["delta_tokens_pct"] == -43.7
    assert paires["fusion"]["notes_identiques"] == 25
    assert paires["fusion"]["note_moyenne"] == 0.667
    assert paires["fusion"]["note_moyenne_reference"] == 0.7

    assert paires["fusion-2"]["run"] == "49840083262"
    assert paires["fusion-2"]["reference"] == "49628970257"
    assert paires["fusion-2"]["delta_tokens_pct"] == -24.1
    assert paires["fusion-2"]["notes_identiques"] == 28
    assert paires["fusion-2"]["note_moyenne"] == 0.7
    assert paires["fusion-2"]["note_moyenne_reference"] == 0.7


def test_results_150_urls_traces() -> None:
    """Vérifie H2 : 150 entrées de traces, 150 trace_id distincts, chaque URL finit par trace_id."""
    data = _charger_results()
    assert len(data["questions"]) == 30

    trace_ids: set[str] = set()
    total_entrees = 0
    for q in data["questions"]:
        assert len(q["runs"]) == 5
        for run_id, info in q["runs"].items():
            total_entrees += 1
            tid = info["trace_id"]
            url = info["trace_url"]
            assert tid, f"trace_id vide pour {run_id}/{q['qid']}"
            assert url.startswith("https://cloud.langfuse.com/project/"), url
            assert url.endswith(f"/traces/{tid}"), f"URL incohérente pour {run_id}/{q['qid']}: {url}"
            trace_ids.add(tid)

    assert total_entrees == 150
    assert len(trace_ids) == 150


def test_results_notes_egales_data_eval() -> None:
    """Vérifie H3 : les 150 notes de results.json égalent celles de data/eval/judge-m5*-notes.jsonl."""
    data = _charger_results()
    notes_attendues: dict[str, dict[str, str]] = {}
    for run_meta in RUNS:
        run_id = run_meta["run"]
        notes_attendues[run_id] = {}
        for ligne in Path(run_meta["notes"]).read_text(encoding="utf-8").splitlines():
            if not ligne.strip():
                continue
            obj = json.loads(ligne)
            notes_attendues[run_id][str(obj["qid"])] = str(obj["note"])

    assert len(data["questions"]) == 30
    for q in data["questions"]:
        qid = q["qid"]
        for run_meta in RUNS:
            run_id = run_meta["run"]
            assert q["runs"][run_id]["note"] == notes_attendues[run_id][qid]


def test_results_chunks_m4() -> None:
    """Vérifie H4 : retraits stables recalculés depuis data/eval/m4-chunk-importance.json."""
    data = _charger_results()
    m4 = json.loads(M4_PATH.read_text(encoding="utf-8"))

    retraits_attendus = []
    for qid, qdata in m4["questions"].items():
        if qdata.get("stable") is True:
            for ch in qdata["chunks"]:
                retraits_attendus.append(
                    {
                        "qid": qid,
                        "chunk_id": ch["chunk_id"],
                        "statut": ch["statut"],
                        "tokens": ch["tokens"],
                    }
                )

    chunks = data["chunks"]
    assert len(chunks["retraits"]) == 187
    assert chunks["retraits"] == retraits_attendus
    assert chunks["resume"] == m4["resume"]["chunk_stables"]
    assert chunks["tokens"] == m4["resume"]["tokens_chunks_stables"]


def test_results_tokens_par_run() -> None:
    """Vérifie H5 : la somme des tokens_prompt par question égale le total du run."""
    data = _charger_results()
    for run_obj in data["runs"]:
        run_id = run_obj["run"]
        somme_tokens = sum(q["runs"][run_id]["tokens_prompt"] for q in data["questions"])
        somme_appels = sum(q["runs"][run_id]["n_appels"] for q in data["questions"])
        assert somme_tokens == run_obj["tokens_prompt"]
        assert somme_appels == run_obj["appels"]


def test_build_results_deterministe_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie H6 : deux exécutions sur la même fixture produisent des octets identiques."""
    artefacts_dir, summary_path, m4_path, fake_runs = _creer_fixture_complete(tmp_path)

    import lab.langfuse_export as export_mod

    monkeypatch.setattr(export_mod, "RUNS", fake_runs)

    from lab.build_results import main

    out1 = tmp_path / "results1.json"
    out2 = tmp_path / "results2.json"
    main(["--artefacts", str(artefacts_dir), "--summary", str(summary_path), "--m4", str(m4_path), "--sortie", str(out1)])
    main(["--artefacts", str(artefacts_dir), "--summary", str(summary_path), "--m4", str(m4_path), "--sortie", str(out2)])

    assert out1.read_bytes() == out2.read_bytes()


def test_build_results_sans_reseau(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie H6 : lab.build_results n'importe ni langfuse, ni requests, ni httpx."""
    artefacts_dir, summary_path, m4_path, fake_runs = _creer_fixture_complete(tmp_path)

    import lab.langfuse_export as export_mod

    monkeypatch.setattr(export_mod, "RUNS", fake_runs)
    for mod_name in ("langfuse", "requests", "httpx"):
        sys.modules.pop(mod_name, None)

    from lab.build_results import main

    out = tmp_path / "results.json"
    main(["--artefacts", str(artefacts_dir), "--summary", str(summary_path), "--m4", str(m4_path), "--sortie", str(out)])

    for mod_name in ("langfuse", "requests", "httpx"):
        assert mod_name not in sys.modules


def test_build_results_refuse_url_manquante(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie H7 : une URL de trace manquante dans summary.json lève ValueError."""
    artefacts_dir, summary_path, m4_path, fake_runs = _creer_fixture_complete(tmp_path)
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    del summary["traces"][fake_runs[0]["run"]]["m09"]
    summary_path.write_text(json.dumps(summary, ensure_ascii=False), encoding="utf-8")

    import lab.langfuse_export as export_mod

    monkeypatch.setattr(export_mod, "RUNS", fake_runs)

    from lab.build_results import main

    out = tmp_path / "results.json"
    with pytest.raises(ValueError, match="m09"):
        main(["--artefacts", str(artefacts_dir), "--summary", str(summary_path), "--m4", str(m4_path), "--sortie", str(out)])


def test_results_poids_borne() -> None:
    """Vérifie H8 : data/site/results.json pèse au plus 150 Ko."""
    assert RESULTS_PATH.is_file(), f"Fichier absent : {RESULTS_PATH}"
    assert RESULTS_PATH.stat().st_size <= 150 * 1024


def test_build_results_projet() -> None:
    """Vérifie H1-H7 (M6-D1b) : _construire_projet reflète les sources du dépôt sans valeur en dur."""
    from agent import config as agent_config
    from lab.build_results import CORPUS_NOM, _construire_projet, _lire_modele_juge
    from rag import chunking, corpus
    from rag import config as rag_config

    projet = _construire_projet()

    pages_path = Path("data/corpus/pages.jsonl")
    nb_lignes = sum(1 for l in pages_path.read_text(encoding="utf-8").splitlines() if l.strip())
    pages = corpus.load_pages(rag_config.DEFAULT_PAGES_PATH)
    chunks = chunking.make_chunks(pages, agent_config.AGENT_VARIANT)

    source_md = Path("data/corpus/SOURCE.md").read_text(encoding="utf-8")
    assert "Lois du Jeu 2026/27" in source_md
    assert "IFAB" in source_md

    assert projet["corpus"] == {
        "nom": CORPUS_NOM,
        "demi_pages": nb_lignes,
        "chunks": len(chunks),
        "variante": agent_config.AGENT_VARIANT,
    }
    assert projet["agent"] == {
        "modele": agent_config.AGENT_LLM["model"],
        "k": agent_config.AGENT_K,
        "max_tours": agent_config.MAX_TOURS,
        "variante": agent_config.AGENT_VARIANT,
    }
    assert projet["embeddings"] == {
        "modele": rag_config.EMBEDDING_MODEL,
        "dimension": rag_config.EMBEDDING_DIM,
    }

    accord = json.loads(Path("data/eval/accord-m2.json").read_text(encoding="utf-8"))
    assert projet["juge"] == {
        "modele": _lire_modele_juge(),
        "accord": accord["accord_brut"],
        "kappa": accord["kappa"],
        "n_communes": accord["n_communes"],
    }

    qs = json.loads(Path("data/questions-m3.json").read_text(encoding="utf-8"))
    assert projet["questions"] == {
        "total": len(qs),
        "distracteurs": sum(1 for q in qs if q.get("distractor")),
        "enchainees": sum(1 for q in qs if bool(q.get("chained"))),
    }


def test_build_results_projet_fichier_a_jour() -> None:
    """Vérifie H8 (M6-D1b) : data/site/results.json['projet'] égale _construire_projet()."""
    from lab.build_results import _construire_projet

    data = _charger_results()
    assert "projet" in data
    assert data["projet"] == _construire_projet()


def test_build_results_projet_cles_existantes(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Vérifie H9 (M6-D1b) : les 4 clés existantes sont présentes et 'projet' est en dernier."""
    data = _charger_results()
    assert list(data.keys()) == ["paires", "runs", "questions", "chunks", "projet", "methode"]

    artefacts_dir, summary_path, m4_path, fake_runs = _creer_fixture_complete(tmp_path)
    import lab.langfuse_export as export_mod

    monkeypatch.setattr(export_mod, "RUNS", fake_runs)
    from lab.build_results import construire_results

    res = construire_results(artefacts_dir, summary_path, m4_path=m4_path)
    assert list(res.keys()) == ["paires", "runs", "questions", "chunks", "projet", "methode"]


def test_build_results_methode() -> None:
    """Vérifie le bloc 'methode' : accords M2 et M3 et bruit de rejeu recalculés depuis les fichiers."""
    from lab.build_results import _construire_methode

    methode = _construire_methode()
    accord_m2 = json.loads(Path("data/eval/accord-m2.json").read_text(encoding="utf-8"))
    accord_m3 = json.loads(Path("data/eval/accord-m3.json").read_text(encoding="utf-8"))
    assert [c["jeu"] for c in methode["calibration"]] == ["M2", "M3"]
    assert methode["calibration"][0]["n_communes"] == accord_m2["n_communes"] == 39
    assert methode["calibration"][1]["accord"] == accord_m3["accord_brut"] == 0.9

    rejeux: dict[str, dict[str, str]] = {}
    for ligne in Path("data/eval/m4-ablation-notes.jsonl").read_text(encoding="utf-8").splitlines():
        entree = json.loads(ligne)
        if entree["niveau"] == "bruit":
            rejeux.setdefault(entree["qid"], {})[entree["variante"]] = entree["note"]
    assert methode["bruit_repetition"]["questions"] == len(rejeux) == 30
    assert methode["bruit_repetition"]["notes_differentes"] == sum(
        1 for n in rejeux.values() if n["rep-1"] != n["rep-2"]
    ) == 3


def test_build_results_methode_fichier_a_jour() -> None:
    """Vérifie que data/site/results.json['methode'] égale _construire_methode()."""
    from lab.build_results import _construire_methode

    data = _charger_results()
    assert data["methode"] == _construire_methode()
