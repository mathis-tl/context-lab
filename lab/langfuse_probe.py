"""Sonde M6-LF0 : envoie une trace d'agent vers Langfuse Cloud et relit l'ingestion."""

from __future__ import annotations

import json
import os
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

TRACE_DEFAUT = Path("tests/fixtures/m3-traces-mini/m09-5.json")
NOTES_DEFAUT = Path("data/eval/judge-m3-notes.jsonl")
SORTIE_DEFAUT = Path("results/langfuse-probe/summary.json")
CHAMPS_REQUIS = ("node", "prompt", "response", "qid")


def charger_trace_agent(path: Path) -> dict[str, Any]:
    """Charge une trace JSON d'agent et vérifie la présence des champs requis.

    Entrée : path (Path vers un fichier JSON de trace d'agent).
    Comment : lit le JSON puis vérifie la présence de node, prompt, response et qid.
    Sortie : dictionnaire représentant la trace.
    Piège : lève ValueError si un champ requis manque ou vaut None.
    """
    data = json.loads(path.read_text(encoding="utf-8"))
    manquants = [c for c in CHAMPS_REQUIS if c not in data or data[c] is None]
    if manquants:
        raise ValueError(f"Champs manquants dans la trace {path} : {', '.join(manquants)}")
    return data


def _charger_note_juge(path: Path, qid: str) -> str:
    """Lit la note du juge associée à un identifiant de question dans un JSONL.

    Entrée : path (Path vers judge-m3-notes.jsonl), qid (identifiant ex. 'm09').
    Comment : parcourt les lignes JSON non vides et retourne le champ 'note' correspondant.
    Sortie : note sous forme de chaîne (ex. 'faux').
    Piège : lève ValueError si aucune entrée ne correspond à qid.
    """
    for ligne in path.read_text(encoding="utf-8").splitlines():
        if not ligne.strip():
            continue
        entree = json.loads(ligne)
        if entree.get("qid") == qid and entree.get("note") is not None:
            return str(entree["note"])
    raise ValueError(f"Note introuvable pour {qid} dans {path}")


def _resoudre_propagate_attributes(client: Any) -> Callable[..., Any]:
    """Retourne le gestionnaire de contexte propagate_attributes pour le client donné.

    Entrée : client (client Langfuse réel ou FakeClient de test).
    Comment : utilise la méthode du client si présente, sinon importe langfuse à la volée.
    Sortie : fonction/méthode context manager propagate_attributes.
    """
    methode = getattr(client, "propagate_attributes", None)
    if methode is not None:
        return methode
    from langfuse import propagate_attributes

    return propagate_attributes


def envoyer_trace(client: Any, trace: dict[str, Any], note: str, run_id: str) -> str:
    """Envoie une trace d'agent comme génération Langfuse avec note et statut public.

    Entrée : client (Langfuse ou FakeClient), trace (dict validé), note (str), run_id (str).
    Comment : ouvre propagate_attributes, crée une observation 'generation', attache le
        score catégoriel du juge, rend la trace publique et ferme l'observation.
    Sortie : identifiant de trace (str).
    """
    propagate_fn = _resoudre_propagate_attributes(client)
    usage = trace.get("usage") or {}
    usage_details: dict[str, int] = (
        {
            "input": int(usage.get("prompt_tokens", 0)),
            "output": int(usage.get("output_tokens", 0)),
        }
        if usage
        else {}
    )
    metadata_obs = {
        "from_cache": bool(trace.get("from_cache", False)),
        "segments": len(trace.get("segments") or []),
    }

    with propagate_fn(
        trace_name=f"context-lab {trace['qid']}",
        tags=["sonde", "m6-lf0"],
        metadata={"run_agent": run_id},
    ):
        obs = client.start_observation(
            name=trace["node"],
            as_type="generation",
            input=trace["prompt"],
            output=trace["response"],
            model="gemini-3.5-flash-lite",
            usage_details=usage_details,
            metadata=metadata_obs,
        )
        obs.score_trace(
            name="juge",
            value=note,
            data_type="CATEGORICAL",
            comment="gemma-4-26b-a4b-it",
        )
        obs.set_trace_as_public()
        obs.end()
        return str(obs.trace_id)


def _extraire_items(reponse: Any) -> list[Any]:
    """Extrait la liste d'éléments depuis une réponse paginée ou une liste brute.

    Entrée : reponse (objet avec attribut .data, dict ou liste).
    Comment : lit .data si présent, sinon retourne la séquence telle quelle.
    Sortie : liste d'éléments (vide si None).
    """
    if isinstance(reponse, dict):
        return list(reponse.get("data") or [])
    data = getattr(reponse, "data", reponse)
    return list(data or [])


def _filtrer_par_trace(items: list[Any], trace_id: str) -> list[Any]:
    """Filtre côté client les observations ou scores appartenant à trace_id.

    Entrée : items (liste d'objets ou dicts), trace_id (str).
    Comment : compare trace_id (attribut ou clé) pour éviter tout mélange entre traces.
    Sortie : sous-liste correspondant à trace_id.
    """
    resultat = []
    for item in items:
        item_tid = item.get("trace_id") if isinstance(item, dict) else getattr(item, "trace_id", None)
        if item_tid == trace_id:
            resultat.append(item)
    return resultat


def _extraire_usage(obs: Any) -> dict[str, Any]:
    """Extrait un dictionnaire d'usage tokens depuis une observation relue.

    Entrée : obs (objet observation ou dict).
    Comment : lit usage_details puis usage, en convertissant en dict si besoin.
    Sortie : dictionnaire de compteurs (vide si absent).
    """
    for cle in ("usage_details", "usage"):
        val = obs.get(cle) if isinstance(obs, dict) else getattr(obs, cle, None)
        if isinstance(val, dict):
            return dict(val)
        if val is not None and hasattr(val, "model_dump"):
            return dict(val.model_dump())
    return {}


def verifier_relecture(
    client: Any,
    trace_id: str,
    essais: int = 12,
    pause_s: float = 10,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Relit l'observation et le score ingérés par l'API Langfuse avec réessais.

    Entrée : client, trace_id (str), essais (int >= 1), pause_s (float), sleep (callable).
    Comment : interroge observations.get_many et scores.get_many jusqu'à trouver au moins
        1 observation et 1 score pour trace_id, en attendant pause_s entre essais.
    Sortie : dict {observations, scores, usage, public_url, essais}.
    """
    observations: list[Any] = []
    scores: list[Any] = []
    tentative = 0

    for tentative in range(1, essais + 1):
        obs_brutes = _extraire_items(client.api.observations.get_many(trace_id=trace_id))
        scores_bruts = _extraire_items(client.api.scores.get_many())
        observations = _filtrer_par_trace(obs_brutes, trace_id)
        scores = _filtrer_par_trace(scores_bruts, trace_id)
        if len(observations) >= 1 and len(scores) >= 1:
            return {
                "observations": len(observations),
                "scores": len(scores),
                "usage": _extraire_usage(observations[0]),
                "public_url": client.get_trace_url(trace_id=trace_id),
                "essais": tentative,
            }
        if tentative < essais:
            sleep(pause_s)

    return {
        "observations": len(observations),
        "scores": len(scores),
        "usage": _extraire_usage(observations[0]) if observations else {},
        "public_url": client.get_trace_url(trace_id=trace_id),
        "essais": tentative,
    }


def main() -> None:
    """Point d'entrée CLI de la sonde Langfuse M6-LF0.

    Entrée : aucune (lit LANGFUSE_PUBLIC_KEY, LANGFUSE_SECRET_KEY, LANGFUSE_BASE_URL).
    Comment : vérifie les secrets sans les afficher, contrôle auth_check(), envoie la
        trace m09-5 avec sa note M3, flush, relit via API et écrit summary.json.
    Sortie : aucune (code de sortie 1 si la relecture ne trouve pas 1 obs et 1 score).
    """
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
    from langfuse import Langfuse

    client = Langfuse(public_key=public_key, secret_key=secret_key, base_url=base_url)
    if not client.auth_check():
        raise RuntimeError("Échec de l'authentification Langfuse (auth_check=False)")

    trace = charger_trace_agent(TRACE_DEFAUT)
    note = _charger_note_juge(NOTES_DEFAUT, str(trace["qid"]))
    run_id = os.environ.get("GITHUB_RUN_ID", "local")

    trace_id = envoyer_trace(client, trace, note=note, run_id=run_id)
    client.flush()
    summary = verifier_relecture(client, trace_id)
    summary["trace_id"] = trace_id

    SORTIE_DEFAUT.parent.mkdir(parents=True, exist_ok=True)
    SORTIE_DEFAUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")

    if summary["observations"] != 1 or summary["scores"] != 1:
        sys.exit(1)


if __name__ == "__main__":
    main()
