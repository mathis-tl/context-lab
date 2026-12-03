"""Construction et écriture des traces complètes par appel LLM (M2)."""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

# Types de segments autorisés en M2 (aucun segment 'memory' en M2).
SEGMENT_TYPES = ("system", "question", "chunk", "tool_output", "history")


def estimate_tokens(text: str) -> int:
    """Estime le nombre de tokens d'un texte par division par 4 arrondie au supérieur.

    Entrée : text (str).
    Comment : calcule ceil(len(text) / 4). Cette estimation (_est) ne remplace pas un
    tokenizer Gemini local (indisponible en M2). Exemple : 10 caractères -> 3 tokens.
    Sortie : entier >= 0 (0 si texte vide).
    """
    return math.ceil(len(text) / 4)


def make_segment(seg_id: str, seg_type: str, source: str, text: str) -> dict[str, Any]:
    """Crée un segment de contexte typé avec son estimation de tokens.

    Entrée : seg_id (str) ; seg_type (str dans SEGMENT_TYPES) ; source (str) ; text (str).
    Comment : vérifie que seg_type est autorisé puis calcule n_tokens_est.
    Sortie : dict {id, type, source, text, n_tokens_est}.
    Piège : lève ValueError si seg_type n'appartient pas à SEGMENT_TYPES.
    """
    if seg_type not in SEGMENT_TYPES:
        raise ValueError(f"Type de segment invalide : {seg_type!r} (attendu : {SEGMENT_TYPES}).")
    return {
        "id": seg_id,
        "type": seg_type,
        "source": source,
        "text": text,
        "n_tokens_est": estimate_tokens(text),
    }


def assemble_prompt(segments: list[dict[str, Any]]) -> tuple[str, list[dict[str, Any]]]:
    """Concatène les segments dans l'ordre pour former le prompt exact envoyé au LLM.

    Entrée : segments (list[dict]), liste ordonnée de segments créés par make_segment.
    Comment : joint les champs text sans séparateur ajouté afin de garantir l'invariant
    de reconstruction caractère pour caractère pour les ablations M4.
    Sortie : tuple (prompt, segments).
    """
    prompt = "".join(seg["text"] for seg in segments)
    return prompt, segments


def write_trace(
    traces_dir: Path,
    qid: str,
    call_idx: int,
    node: str,
    prompt: str,
    segments: list[dict[str, Any]],
    response: str,
    usage: dict[str, int] | None,
    from_cache: bool,
    parse_error: bool,
    sources_invalides: list[str] | None = None,
    error: dict[str, Any] | None = None,
) -> tuple[str, Path]:
    """Enregistre la trace JSON complète d'un appel LLM dans traces/<qid>-<n>.json.

    Entrée : traces_dir (Path) ; qid (str) ; call_idx (int >= 1) ; node (str) ;
    prompt (str) ; segments (list[dict]) ; response (str) ; usage (dict | None si cache) ;
    from_cache (bool) ; parse_error (bool) ; sources_invalides (list[str] optionnelle) ;
    error (dict optionnel décrivant un échec LLMCallError).
    Comment : vérifie l'invariant concat(segments) == prompt puis écrit le fichier JSON.
    Sortie : tuple (trace_id, path).
    Piège : lève ValueError si la concaténation des segments ne reproduit pas prompt.
    """
    if "".join(seg["text"] for seg in segments) != prompt:
        raise ValueError("Invariant violé : la concaténation des segments diffère du prompt.")
    traces_dir.mkdir(parents=True, exist_ok=True)
    trace_id = f"{qid}-{call_idx}"
    out_path = traces_dir / f"{trace_id}.json"
    payload = {
        "qid": qid,
        "node": node,
        "prompt": prompt,
        "segments": segments,
        "response": response,
        "usage": usage,
        "from_cache": from_cache,
        "parse_error": parse_error,
        "sources_invalides": list(sources_invalides or []),
    }
    if error is not None:
        payload["error"] = error
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return trace_id, out_path
