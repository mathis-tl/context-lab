"""Constructeur déterministe de data/site/results.json pour le site statique M6 (0 réseau)."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from agent import config as agent_config
from lab import langfuse_export as export_mod
from rag import chunking, corpus
from rag import config as rag_config

M4_DEFAUT = Path("data/eval/m4-chunk-importance.json")
SORTIE_DEFAUT = Path("data/site/results.json")
ACCORD_M2_DEFAUT = Path("data/eval/accord-m2.json")
ACCORD_M3_DEFAUT = Path("data/eval/accord-m3.json")
M4_NOTES_DEFAUT = Path("data/eval/m4-ablation-notes.jsonl")
ABLA_JUDGE_PATH = Path("lab/ablation_judge.py")
CORPUS_NOM = "Lois du Jeu IFAB 2026/27"

PAIRES: tuple[tuple[str, str, str], ...] = (
    ("evaluer-m5", "48514512376", "48791250354"),
    ("fusion", "49625494974", "49628970257"),
    ("fusion-2", "49840083262", "49628970257"),
)

BAREME: dict[str, float] = {
    "juste": 1.0,
    "partiel": 0.5,
    "faux": 0.0,
}


def _resumer_run(
    run_id: str,
    politique: str,
    entrees: list[dict[str, Any]],
) -> dict[str, Any]:
    """Agrège les tokens, appels et notes d'un run préparé.

    Entrée : run_id (str), politique (str), entrees (list[dict] issue de preparer_run).
    Comment : additionne prompt_tokens, output_tokens et le nombre d'appels sur toutes
        les questions, puis compte les occurrences de juste, partiel et faux.
    Sortie : dict {run, politique, tokens_prompt, tokens_sortie, appels, notes}.
    Piège : lève ValueError si une note sort du barème juste/partiel/faux.
    """
    notes_compteur = {"juste": 0, "partiel": 0, "faux": 0}
    tokens_prompt = 0
    tokens_sortie = 0
    appels = 0

    for entree in entrees:
        note = str(entree["note"])
        if note not in notes_compteur:
            raise ValueError(f"Note inconnue '{note}' pour {run_id}/{entree['qid']}")
        notes_compteur[note] += 1
        appels += len(entree["appels"])
        for appel in entree["appels"]:
            tokens_prompt += int(appel["prompt_tokens"])
            tokens_sortie += int(appel["output_tokens"])

    return {
        "run": run_id,
        "politique": politique,
        "tokens_prompt": tokens_prompt,
        "tokens_sortie": tokens_sortie,
        "appels": appels,
        "notes": notes_compteur,
    }


def _note_moyenne(entrees: list[dict[str, Any]]) -> float:
    """Calcule la note moyenne arrondie à 3 décimales selon BAREME."""
    if not entrees:
        return 0.0
    total = sum(BAREME[str(e["note"])] for e in entrees)
    return round(total / len(entrees), 3)


def _construire_paires(
    runs_prepares: dict[str, list[dict[str, Any]]],
    runs_resume: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Construit les 3 comparaisons appariées (politique contre référence).

    Entrée : runs_prepares (dict {run_id: entrees}), runs_resume (dict {run_id: résumé}).
    Comment : pour chaque paire de PAIRES, calcule delta_tokens_pct arrondi à 1 décimale,
        le nombre de questions ayant exactement la même note et les notes moyennes.
    Sortie : list[dict] dans l'ordre de PAIRES.
    Piège : lève ValueError si les deux runs n'ont pas les mêmes questions ou si
        tokens_prompt_reference vaut 0.
    """
    paires: list[dict[str, Any]] = []
    for politique, run_id, ref_id in PAIRES:
        entrees_run = runs_prepares[run_id]
        entrees_ref = runs_prepares[ref_id]
        notes_ref = {str(e["qid"]): str(e["note"]) for e in entrees_ref}
        notes_run = {str(e["qid"]): str(e["note"]) for e in entrees_run}
        if set(notes_run) != set(notes_ref):
            raise ValueError(f"Questions différentes entre {run_id} et {ref_id}")

        tok_run = int(runs_resume[run_id]["tokens_prompt"])
        tok_ref = int(runs_resume[ref_id]["tokens_prompt"])
        if tok_ref <= 0:
            raise ValueError(f"tokens_prompt_reference nul ou négatif pour {ref_id}")

        identiques = sum(1 for qid, note in notes_run.items() if note == notes_ref[qid])
        paires.append(
            {
                "politique": politique,
                "run": run_id,
                "reference": ref_id,
                "delta_tokens_pct": round(100.0 * (tok_run / tok_ref - 1.0), 1),
                "notes_identiques": identiques,
                "note_moyenne": _note_moyenne(entrees_run),
                "note_moyenne_reference": _note_moyenne(entrees_ref),
                "tokens_prompt": tok_run,
                "tokens_prompt_reference": tok_ref,
            }
        )
    return paires


def _construire_questions(
    runs_prepares: dict[str, list[dict[str, Any]]],
    traces_summary: dict[str, Any],
) -> list[dict[str, Any]]:
    """Construit la matrice des questions avec notes, tokens et URLs Langfuse par run.

    Entrée : runs_prepares (dict {run_id: entrees}), traces_summary (dict summary['traces']).
    Comment : suit l'ordre des questions du premier run de RUNS et associe à chaque
        run_id la note, la somme des prompt_tokens, n_appels, trace_id et trace_url.
    Sortie : list[dict] prête pour l'écran 5 du site.
    Piège : lève ValueError si une trace_id ou trace_url manque dans traces_summary.
    """
    par_run_qid: dict[str, dict[str, dict[str, Any]]] = {
        run_id: {str(e["qid"]): e for e in entrees}
        for run_id, entrees in runs_prepares.items()
    }
    premier_run = export_mod.RUNS[0]["run"]
    questions: list[dict[str, Any]] = []

    for entree_ref in runs_prepares[premier_run]:
        qid = str(entree_ref["qid"])
        runs_q: dict[str, dict[str, Any]] = {}
        for run_meta in export_mod.RUNS:
            run_id = run_meta["run"]
            entree = par_run_qid[run_id].get(qid)
            if entree is None:
                raise ValueError(f"Question {qid} absente du run {run_id}")

            trace_info = traces_summary.get(run_id, {}).get(qid)
            if not trace_info:
                raise ValueError(
                    f"Trace manquante dans summary.json pour {run_id}/{qid}"
                )
            trace_id = str(trace_info.get("trace_id") or "").strip()
            trace_url = str(trace_info.get("url") or "").strip()
            if not trace_id or not trace_url:
                raise ValueError(
                    f"URL ou trace_id manquant dans summary.json pour {run_id}/{qid}"
                )

            runs_q[run_id] = {
                "note": str(entree["note"]),
                "tokens_prompt": sum(int(a["prompt_tokens"]) for a in entree["appels"]),
                "n_appels": len(entree["appels"]),
                "trace_id": trace_id,
                "trace_url": trace_url,
            }

        questions.append(
            {
                "qid": qid,
                "question": str(entree_ref["question"]),
                "runs": runs_q,
            }
        )
    return questions


def _construire_chunks(m4_path: Path) -> dict[str, Any]:
    """Extrait les retraits stables et leurs totaux depuis m4-chunk-importance.json.

    Entrée : m4_path (Path du rapport M4).
    Comment : ne retient que les questions où stable is True, collecte chaque retrait
        (qid, chunk_id, statut, tokens) et cumule comptes et tokens par statut.
    Sortie : dict {retraits, resume, tokens}.
    Piège : lève ValueError si un statut inattendu apparaît sur une question stable.
    """
    m4 = json.loads(m4_path.read_text(encoding="utf-8"))
    retraits: list[dict[str, Any]] = []
    resume = {"utile": 0, "neutre": 0, "genant": 0}
    tokens = {"utile": 0, "neutre": 0, "genant": 0, "total": 0}

    for qid, qdata in m4["questions"].items():
        if qdata.get("stable") is not True:
            continue
        for ch in qdata["chunks"]:
            statut = str(ch["statut"])
            if statut not in resume:
                raise ValueError(f"Statut inattendu '{statut}' sur question stable {qid}")
            tok = int(ch["tokens"])
            retraits.append(
                {
                    "qid": str(qid),
                    "chunk_id": str(ch["chunk_id"]),
                    "statut": statut,
                    "tokens": tok,
                }
            )
            resume[statut] += 1
            tokens[statut] += tok
            tokens["total"] += tok

    return {
        "retraits": retraits,
        "resume": resume,
        "tokens": tokens,
    }


def _lire_modele_juge(judge_source_path: Path = ABLA_JUDGE_PATH) -> str:
    """Extrait DEFAULT_JUDGE_MODEL depuis lab/ablation_judge.py sans l'importer.

    Entrée : judge_source_path (Path du module juge).
    Comment : lit le texte du fichier et cherche l'affectation DEFAULT_JUDGE_MODEL = "..."
        pour éviter d'importer agent.llm (qui charge requests et httpx).
    Sortie : nom du modèle (str).
    Piège : lève ValueError si la constante est introuvable.
    """
    contenu = judge_source_path.read_text(encoding="utf-8")
    match = re.search(
        r'^DEFAULT_JUDGE_MODEL\s*=\s*["\']([^"\']+)["\']',
        contenu,
        flags=re.MULTILINE,
    )
    if not match:
        raise ValueError(f"DEFAULT_JUDGE_MODEL introuvable dans {judge_source_path}")
    return match.group(1)


def _construire_projet(
    questions_path: Path = export_mod.QUESTIONS_M3_DEFAUT,
    pages_path: Path = rag_config.DEFAULT_PAGES_PATH,
    accord_path: Path = ACCORD_M2_DEFAUT,
    judge_source_path: Path = ABLA_JUDGE_PATH,
) -> dict[str, Any]:
    """Assemble les métadonnées vérifiées du projet depuis les fichiers du dépôt.

    Entrée : questions_path (Path), pages_path (Path), accord_path (Path),
        judge_source_path (Path).
    Comment : lit les pages et recalcule les chunks selon AGENT_VARIANT, lit les
        constantes de configuration agent et embeddings, extrait le modèle du juge
        sans import réseau, charge l'accord M2 et compte les questions/distracteurs.
    Sortie : dict {corpus, agent, embeddings, juge, questions} prêt pour results.json.
    Piège : ne jamais importer lab.ablation_judge directement (tire requests/httpx).
    """
    variante = agent_config.AGENT_VARIANT
    pages = corpus.load_pages(pages_path)
    chunks = chunking.make_chunks(pages, variante)
    accord = json.loads(accord_path.read_text(encoding="utf-8"))
    questions = json.loads(questions_path.read_text(encoding="utf-8"))

    return {
        "corpus": {
            "nom": CORPUS_NOM,
            "demi_pages": len(pages),
            "chunks": len(chunks),
            "variante": variante,
        },
        "agent": {
            "modele": str(agent_config.AGENT_LLM["model"]),
            "k": int(agent_config.AGENT_K),
            "max_tours": int(agent_config.MAX_TOURS),
            "variante": variante,
        },
        "embeddings": {
            "modele": rag_config.EMBEDDING_MODEL,
            "dimension": int(rag_config.EMBEDDING_DIM),
        },
        "juge": {
            "modele": _lire_modele_juge(judge_source_path),
            "accord": float(accord["accord_brut"]),
            "kappa": float(accord["kappa"]),
            "n_communes": int(accord["n_communes"]),
        },
        "questions": {
            "total": len(questions),
            "distracteurs": sum(1 for q in questions if q.get("distractor")),
            "enchainees": sum(1 for q in questions if bool(q.get("chained"))),
        },
    }


def _construire_methode(
    accord_m2_path: Path = ACCORD_M2_DEFAUT,
    accord_m3_path: Path = ACCORD_M3_DEFAUT,
    m4_notes_path: Path = M4_NOTES_DEFAUT,
) -> dict[str, Any]:
    """Assemble les mesures de fiabilité affichées sur l'écran « Méthode et limites ».

    Entrée : accord_m2_path (Path), accord_m3_path (Path), m4_notes_path (Path),
        fichiers JSON d'accord juge/humain et JSONL des notes du juge sur les rejeux M4.
    Comment : lit les deux accords, puis compare pour chaque question la note du rejeu
        `rep-1` à celle du rejeu `rep-2` (même prompt joué deux fois, niveau `bruit`).
    Sortie : dict {calibration: [M2, M3], bruit_repetition: {questions, notes_differentes}}.
    Piège : lève ValueError si une question n'a pas ses deux rejeux notés.
    """
    calibration = []
    for jeu, chemin in (("M2", accord_m2_path), ("M3", accord_m3_path)):
        accord = json.loads(chemin.read_text(encoding="utf-8"))
        calibration.append(
            {
                "jeu": jeu,
                "n_communes": int(accord["n_communes"]),
                "accord": float(accord["accord_brut"]),
                "kappa": float(accord["kappa"]),
            }
        )
    rejeux: dict[str, dict[str, str]] = {}
    for ligne in m4_notes_path.read_text(encoding="utf-8").splitlines():
        entree = json.loads(ligne)
        if entree.get("niveau") == "bruit":
            rejeux.setdefault(entree["qid"], {})[entree["variante"]] = entree["note"]
    for qid, notes in rejeux.items():
        if set(notes) != {"rep-1", "rep-2"}:
            raise ValueError(f"Rejeux de bruit incomplets pour {qid} : {sorted(notes)}")
    return {
        "calibration": calibration,
        "bruit_repetition": {
            "questions": len(rejeux),
            "notes_differentes": sum(1 for n in rejeux.values() if n["rep-1"] != n["rep-2"]),
        },
    }


def construire_results(
    artefacts_dir: Path,
    summary_path: Path,
    m4_path: Path = M4_DEFAUT,
    questions_path: Path = export_mod.QUESTIONS_M3_DEFAUT,
) -> dict[str, Any]:
    """Assemble le dictionnaire complet results.json de façon déterministe.

    Entrée : artefacts_dir (Path), summary_path (Path), m4_path (Path),
        questions_path (Path).
    Comment : prépare les 5 runs via preparer_tous_runs, lit traces dans summary.json
        et les retraits stables dans m4_path, puis construit paires, runs, questions,
        chunks, projet et methode.
    Sortie : dict prêt à être sérialisé en JSON sans horodatage.
    """
    runs_prepares = export_mod.preparer_tous_runs(
        artefacts_dir,
        questions_path=questions_path,
    )
    summary = json.loads(summary_path.read_text(encoding="utf-8"))
    traces_summary = summary.get("traces")
    if not traces_summary:
        raise ValueError(f"Clé 'traces' absente ou invalide dans {summary_path}")

    runs_liste = [
        _resumer_run(r["run"], r["politique"], runs_prepares[r["run"]])
        for r in export_mod.RUNS
    ]
    runs_resume = {r["run"]: r for r in runs_liste}

    return {
        "paires": _construire_paires(runs_prepares, runs_resume),
        "runs": runs_liste,
        "questions": _construire_questions(runs_prepares, traces_summary),
        "chunks": _construire_chunks(m4_path),
        "projet": _construire_projet(questions_path=questions_path),
        "methode": _construire_methode(),
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.build_results."""
    parser = argparse.ArgumentParser(description="Générateur déterministe de data/site/results.json.")
    parser.add_argument("--artefacts", type=Path, required=True)
    parser.add_argument("--summary", type=Path, required=True)
    parser.add_argument("--m4", type=Path, default=M4_DEFAUT)
    parser.add_argument("--questions", type=Path, default=export_mod.QUESTIONS_M3_DEFAUT)
    parser.add_argument("--sortie", type=Path, default=SORTIE_DEFAUT)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    """Point d'entrée CLI générant results.json sans aucun appel réseau.

    Entrée : argv (list[str] | None) avec --artefacts, --summary, --sortie.
    Comment : appelle construire_results puis écrit le JSON formaté en UTF-8.
    Sortie : aucune.
    """
    args = _parse_args(argv)
    results = construire_results(
        args.artefacts,
        args.summary,
        m4_path=args.m4,
        questions_path=args.questions,
    )
    args.sortie.parent.mkdir(parents=True, exist_ok=True)
    args.sortie.write_text(
        json.dumps(results, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


if __name__ == "__main__":
    main()
