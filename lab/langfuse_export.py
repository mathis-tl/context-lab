"""Exportateur Langfuse M6-LF1 des 5 runs appariés de M5 (sans appel LLM)."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from agent.config import AGENT_LLM

QUESTIONS_M3_DEFAUT = Path("data/questions-m3.json")
SORTIE_DEFAUT = Path("results/langfuse-export/summary.json")

RUNS: list[dict[str, str]] = [
    {
        "run": "48791250354",
        "politique": "aucune",
        "artefact": "agent-run-results-m3",
        "notes": "data/eval/judge-m5d-ref-notes.jsonl",
    },
    {
        "run": "48514512376",
        "politique": "evaluer-m5",
        "artefact": "agent-run-results-m3-evaluer-m5",
        "notes": "data/eval/judge-m5d-notes.jsonl",
    },
    {
        "run": "49628970257",
        "politique": "aucune",
        "artefact": "agent-run-results-m3",
        "notes": "data/eval/judge-m5e-ref-notes.jsonl",
    },
    {
        "run": "49625494974",
        "politique": "fusion",
        "artefact": "agent-run-results-m3-fusion",
        "notes": "data/eval/judge-m5e-notes.jsonl",
    },
    {
        "run": "49840083262",
        "politique": "fusion-2",
        "artefact": "agent-run-results-m3-fusion-2",
        "notes": "data/eval/judge-m5e2-notes.jsonl",
    },
]


def _empreinte_appel(prompt: str, response: str | None) -> str:
    """Calcule l'empreinte SHA-256 hexadécimale d'un appel (prompt + réponse).

    Entrée : prompt (str), response (str | None, traitée comme chaîne vide si None).
    Comment : hache ``prompt + "\\x00" + (response or "")`` en UTF-8. Un même prompt
        envoyé en direct dans plusieurs runs peut produire des réponses différentes
        (et donc des output_tokens différents) ; inclure la réponse garantit qu'une
        trace en cache reprend les tokens de l'appel d'origine ayant sa réponse.
    Sortie : empreinte hexadécimale SHA-256 de 64 caractères.
    """
    return hashlib.sha256((prompt + "\x00" + (response or "")).encode("utf-8")).hexdigest()


def _lister_fichiers_traces(dossier: Path) -> list[Path]:
    """Retourne les fichiers JSON de traces d'un dossier de run ou de traces."""
    traces_dir = dossier / "traces"
    if traces_dir.is_dir():
        return sorted(traces_dir.glob("*.json"))
    return sorted(p for p in dossier.glob("*.json") if p.name != "summary.json")


def _resoudre_dossier_run(artefacts_dir: Path, run_id: str, artefact: str) -> Path:
    """Résout le dossier local d'un artefact téléchargé pour un run donné.

    Entrée : artefacts_dir (Path racine), run_id (str), artefact (str nom d'artefact).
    Comment : accepte <run>/<artefact>/answers.jsonl puis <run>/answers.jsonl
        (extraction directe par gh run download -n <nom> -D artefacts/<id>).
    Sortie : Path du dossier contenant answers.jsonl et traces/.
    Piège : lève FileNotFoundError si aucun des deux emplacements n'existe.
    """
    imbrique = artefacts_dir / run_id / artefact
    if (imbrique / "answers.jsonl").is_file():
        return imbrique
    direct = artefacts_dir / run_id
    if (direct / "answers.jsonl").is_file():
        return direct
    raise FileNotFoundError(
        f"Artefact introuvable pour le run {run_id} ({artefact}) dans {artefacts_dir}"
    )


def indexer_tokens(dossiers: list[Path]) -> dict[str, tuple[int, int]]:
    """Indexe (prompt_tokens, output_tokens) par empreinte SHA-256 (prompt + réponse).

    Entrée : dossiers (list[Path] de runs ou de répertoires de traces).
    Comment : parcourt toutes les traces dont usage est non nul et associe
        ``sha256(prompt + "\\x00" + response)`` au couple (prompt_tokens, output_tokens)
        pour permettre la reprise des tokens sur les appels servis depuis le cache
        (usage: null). Inclure la réponse évite les conflits lorsqu'un même prompt a
        produit des réponses (et output_tokens) différentes entre runs.
    Sortie : dict {empreinte: (prompt_tokens, output_tokens)}.
    Piège : lève ValueError si une même empreinte apparaît avec des tokens différents,
        ou FileNotFoundError si un dossier est absent.
    """
    index: dict[str, tuple[int, int]] = {}
    for dossier in dossiers:
        if not dossier.exists():
            raise FileNotFoundError(f"Dossier de traces introuvable : {dossier}")
        for trace_path in _lister_fichiers_traces(dossier):
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            usage = trace.get("usage")
            if usage is None:
                continue
            resp = trace.get("response")
            empreinte = _empreinte_appel(
                str(trace["prompt"]), None if resp is None else str(resp)
            )
            tokens = (int(usage["prompt_tokens"]), int(usage["output_tokens"]))
            if empreinte in index and index[empreinte] != tokens:
                raise ValueError(
                    f"Conflit de tokens pour l'empreinte {empreinte[:12]} : "
                    f"{index[empreinte]} vs {tokens}"
                )
            index[empreinte] = tokens
    return index


def _charger_questions(questions_path: Path) -> dict[str, str]:
    """Charge la table {qid: texte_question} depuis un fichier JSON de questions."""
    items = json.loads(questions_path.read_text(encoding="utf-8"))
    return {str(item["id"]): str(item["question"]) for item in items}


def _charger_notes(notes_path: Path) -> dict[str, dict[str, Any]]:
    """Charge les notes du juge indexées par qid depuis un JSONL."""
    notes: dict[str, dict[str, Any]] = {}
    for ligne in notes_path.read_text(encoding="utf-8").splitlines():
        if not ligne.strip():
            continue
        entree = json.loads(ligne)
        notes[str(entree["qid"])] = entree
    return notes


def preparer_run(
    dossier: Path,
    politique: str,
    run_id: str,
    notes_path: Path,
    index: dict[str, tuple[int, int]],
    questions_path: Path = QUESTIONS_M3_DEFAUT,
) -> list[dict[str, Any]]:
    """Prépare les traces et notes d'un run dans l'ordre exact d'answers.jsonl.

    Entrée : dossier (Path du run), politique (str), run_id (str),
        notes_path (Path du JSONL de notes), index (dict issu d'indexer_tokens),
        questions_path (Path de data/questions-m3.json par défaut).
    Comment : lit answers.jsonl ligne par ligne, suit l'ordre de trace_ids sans
        trier les fichiers, résout les tokens des appels en cache via index
        (empreinte prompt + réponse), et rattache question, réponse et note du juge.
    Sortie : list[dict] prête pour plan_unites et exporter_question.
    Piège : lève ValueError si une trace manque, si une trace en cache n'a pas
        d'origine dans index, ou si une note manque (ou vaut None).
    """
    _ = (politique, run_id)
    answers_path = dossier / "answers.jsonl"
    if not answers_path.is_file():
        raise ValueError(f"Fichier answers.jsonl absent dans {dossier}")

    questions = _charger_questions(questions_path)
    notes = _charger_notes(notes_path)
    traces_dir = dossier / "traces" if (dossier / "traces").is_dir() else dossier

    entrees: list[dict[str, Any]] = []
    for ligne in answers_path.read_text(encoding="utf-8").splitlines():
        if not ligne.strip():
            continue
        ans = json.loads(ligne)
        qid = str(ans["qid"])

        if qid not in questions:
            raise ValueError(f"Question {qid} absente de {questions_path}")
        note_obj = notes.get(qid)
        if note_obj is None or note_obj.get("note") is None:
            raise ValueError(f"Note manquante pour {qid} dans {notes_path}")

        appels: list[dict[str, Any]] = []
        for tid in ans.get("trace_ids") or []:
            trace_path = traces_dir / f"{tid}.json"
            if not trace_path.is_file():
                raise ValueError(f"Trace {tid} manquante dans {traces_dir} ({run_id})")
            trace = json.loads(trace_path.read_text(encoding="utf-8"))
            usage = trace.get("usage")
            if usage is not None:
                prompt_tokens = int(usage["prompt_tokens"])
                output_tokens = int(usage["output_tokens"])
                tokens_repris = False
            else:
                resp = trace.get("response")
                empreinte = _empreinte_appel(
                    str(trace["prompt"]), None if resp is None else str(resp)
                )
                if empreinte not in index:
                    raise ValueError(
                        f"Trace en cache {tid} sans origine dans l'index ({run_id})"
                    )
                prompt_tokens, output_tokens = index[empreinte]
                tokens_repris = True

            appels.append(
                {
                    "node": str(trace["node"]),
                    "prompt": str(trace["prompt"]),
                    "response": str(trace["response"]),
                    "prompt_tokens": prompt_tokens,
                    "output_tokens": output_tokens,
                    "from_cache": bool(trace.get("from_cache", False)),
                    "tokens_repris": tokens_repris,
                }
            )

        entrees.append(
            {
                "qid": qid,
                "question": questions[qid],
                "reponse": str(ans["reponse"]),
                "sources": list(ans.get("sources") or []),
                "contexte_couvre_ancres": bool(ans.get("contexte_couvre_ancres", False)),
                "note": str(note_obj["note"]),
                "justification": str(note_obj.get("justification") or ""),
                "appels": appels,
            }
        )
    return entrees


def preparer_tous_runs(
    artefacts_dir: Path,
    questions_path: Path = QUESTIONS_M3_DEFAUT,
) -> dict[str, list[dict[str, Any]]]:
    """Charge, indexe et prépare les 5 runs appariés depuis artefacts_dir.

    Entrée : artefacts_dir (Path racine des artefacts), questions_path (Path).
    Comment : résout les 5 dossiers définis dans RUNS, construit l'index global
        de tokens sur l'ensemble des 5 runs, puis prépare chaque run dans l'ordre.
    Sortie : dict {run_id: liste d'entrées préparées}.
    """
    dossiers = {
        r["run"]: _resoudre_dossier_run(artefacts_dir, r["run"], r["artefact"])
        for r in RUNS
    }
    index = indexer_tokens(list(dossiers.values()))
    return {
        r["run"]: preparer_run(
            dossiers[r["run"]],
            r["politique"],
            r["run"],
            Path(r["notes"]),
            index,
            questions_path=questions_path,
        )
        for r in RUNS
    }


def plan_unites(runs_prepares: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    """Calcule le décompte d'unités Langfuse et de tokens de prompt par run.

    Entrée : runs_prepares (dict {run_id: liste d'entrées de preparer_run}).
    Comment : chaque question exportée compte 1 trace, 1 observation racine,
        N générations (appels) et 1 score ; somme les prompt_tokens par run.
    Sortie : dict {traces, racines, appels, scores, total, prompt_tokens_par_run}.
    """
    traces = sum(len(entrees) for entrees in runs_prepares.values())
    racines = traces
    appels = sum(
        len(entree["appels"])
        for entrees in runs_prepares.values()
        for entree in entrees
    )
    scores = traces
    prompt_tokens_par_run = {
        run_id: sum(
            int(appel["prompt_tokens"])
            for entree in entrees
            for appel in entree["appels"]
        )
        for run_id, entrees in runs_prepares.items()
    }
    return {
        "traces": traces,
        "racines": racines,
        "appels": appels,
        "scores": scores,
        "total": traces + racines + appels + scores,
        "prompt_tokens_par_run": prompt_tokens_par_run,
    }


def exporter_question(
    client: Any,
    entree: dict[str, Any],
    politique: str,
    run_id: str,
    propagate_fn: Callable[..., Any] | None = None,
) -> str:
    """Exporte une question complète (racine agent, générations et score) vers Langfuse.

    Entrée : client (Langfuse ou FakeClient), entree (dict préparé), politique (str),
        run_id (str), propagate_fn (context manager optionnel fourni par main).
    Comment : génère un trace_id déterministe par seed, propage nom/session/tags/metadata,
        ouvre la racine as_type='agent', crée puis ferme chaque génération enfant,
        attache le score catégoriel du juge et rend la trace publique.
    Sortie : trace_id (str).
    """
    prop_fn = propagate_fn or getattr(client, "propagate_attributes", None)
    if prop_fn is None:
        langfuse_mod = sys.modules.get("langfuse")
        prop_fn = getattr(langfuse_mod, "propagate_attributes", None) if langfuse_mod else None
    if prop_fn is None:
        raise RuntimeError("propagate_attributes requis pour exporter la question.")

    qid = str(entree["qid"])
    trace_id = str(client.create_trace_id(seed=f"context-lab-{run_id}-{qid}"))
    couvre_ancres = "true" if entree["contexte_couvre_ancres"] else "false"

    with (
        prop_fn(
            trace_name=f"{politique} {qid}",
            session_id=f"{politique}-{run_id}",
            tags=["m6-lf1", politique, f"run-{run_id}"],
            metadata={
                "run": run_id,
                "politique": politique,
                "contexte_couvre_ancres": couvre_ancres,
            },
        ),
        client.start_as_current_observation(
            trace_context={"trace_id": trace_id},
            name="agent",
            as_type="agent",
            input=entree["question"],
            output={
                "reponse": entree["reponse"],
                "sources": entree["sources"],
            },
        ) as racine,
    ):
        for appel in entree["appels"]:
            gen = racine.start_observation(
                name=appel["node"],
                as_type="generation",
                input=appel["prompt"],
                output=appel["response"],
                model=AGENT_LLM["model"],
                usage_details={
                    "input": int(appel["prompt_tokens"]),
                    "output": int(appel["output_tokens"]),
                },
                metadata={
                    "from_cache": bool(appel["from_cache"]),
                    "tokens_repris": bool(appel["tokens_repris"]),
                },
            )
            gen.end()

        racine.score_trace(
            name="juge",
            value=entree["note"],
            data_type="CATEGORICAL",
            comment=entree["justification"],
        )
        racine.set_trace_as_public()

    return trace_id


def _afficher_plan(plan: dict[str, Any]) -> None:
    """Affiche le plan d'export (unités et prompt_tokens par run) sur stdout."""
    print(
        f"Plan Langfuse M6-LF1 : {plan['traces']} traces, {plan['racines']} racines, "
        f"{plan['appels']} appels, {plan['scores']} scores -> total {plan['total']} unités"
    )
    for run_meta in RUNS:
        run_id = run_meta["run"]
        tokens = plan["prompt_tokens_par_run"].get(run_id, 0)
        print(f"  - run {run_id} ({run_meta['politique']}) : {tokens} prompt_tokens")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.langfuse_export."""
    parser = argparse.ArgumentParser(description="Exportateur Langfuse M6-LF1 (5 runs M5).")
    parser.add_argument("--artefacts", type=Path, required=True)
    parser.add_argument("--envoyer", action="store_true")
    parser.add_argument("--out", type=Path, default=None)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Point d'entrée CLI de l'exportateur Langfuse M6-LF1.

    Entrée : argv (list[str] | None) avec --artefacts DIR et optionnellement --envoyer.
    Comment : prépare les 5 runs, calcule et affiche le plan avant tout envoi ;
        sans --envoyer, s'arrête sans importer langfuse ni effectuer d'appel réseau ;
        avec --envoyer, lit les secrets d'environnement, vérifie auth_check(),
        exporte les 150 questions, flush() et écrit results/langfuse-export/summary.json.
    Sortie : aucune.
    Piège : lève RuntimeError si un secret manque ou si auth_check() échoue avec --envoyer.
    """
    args = _parse_args(argv)
    runs_prepares = preparer_tous_runs(args.artefacts)
    plan = plan_unites(runs_prepares)
    _afficher_plan(plan)

    if not args.envoyer:
        if args.out is not None:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(
                json.dumps({"envoye": False, "plan": plan, "traces": {}}, indent=2, ensure_ascii=False),
                encoding="utf-8",
            )
        return

    public_key = os.environ.get("LANGFUSE_PUBLIC_KEY", "").strip()
    secret_key = os.environ.get("LANGFUSE_SECRET_KEY", "").strip()
    manquants = [
        nom
        for nom, val in (
            ("LANGFUSE_PUBLIC_KEY", public_key),
            ("LANGFUSE_SECRET_KEY", secret_key),
        )
        if not val
    ]
    if manquants:
        raise RuntimeError(f"Variables d'environnement manquantes : {', '.join(manquants)}")

    base_url = os.environ.get("LANGFUSE_BASE_URL", "https://cloud.langfuse.com").strip()
    from langfuse import Langfuse, propagate_attributes

    client = Langfuse(public_key=public_key, secret_key=secret_key, base_url=base_url)
    if not client.auth_check():
        raise RuntimeError("Échec de l'authentification Langfuse (auth_check=False)")

    traces_resume: dict[str, dict[str, dict[str, str]]] = {}
    for run_meta in RUNS:
        run_id = run_meta["run"]
        politique = run_meta["politique"]
        traces_resume[run_id] = {}
        for entree in runs_prepares[run_id]:
            qid = str(entree["qid"])
            trace_id = exporter_question(
                client,
                entree,
                politique,
                run_id,
                propagate_fn=propagate_attributes,
            )
            traces_resume[run_id][qid] = {
                "politique": politique,
                "trace_id": trace_id,
                "url": str(client.get_trace_url(trace_id=trace_id)),
            }

    client.flush()

    sortie = args.out if args.out is not None else SORTIE_DEFAUT
    sortie.parent.mkdir(parents=True, exist_ok=True)
    sortie.write_text(
        json.dumps(
            {"envoye": True, "plan": plan, "traces": traces_resume},
            indent=2,
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
