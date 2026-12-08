"""Moteur d'ablation du prompt repondre des questions M3 (M4a).

Usage :
  python -m lab.ablation freeze --traces DIR --out PATH
  python -m lab.ablation run --max-calls N --deadline-seconds S --out DIR [--cache PATH] [--niveaux bruit,groupe,chunk]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any

from agent.config import (
    AGENT_LLM,
    DEFAULT_DEADLINE_SECONDS,
    DEFAULT_MAX_CALLS,
)
from agent.graph import chunk_segment, parse_json_tolerant
from agent.llm import (
    CachedLLMClient,
    FakeLLM,
    LLMCallError,
    MaxCallsReached,
    build_llm_params,
    check_llm_budget,
    compute_llm_cache_key,
    load_llm_cache,
    print_budget_plan,
)
from agent.trace import assemble_prompt, estimate_tokens, make_segment
from lab.quota_probe import Reponse
from rag.chunking import make_chunks
from rag.config import DEFAULT_PAGES_PATH
from rag.corpus import load_pages
from rag.embeddings import DeadlineReached

NIVEAUX_M4 = ("bruit", "groupe", "chunk")
NIVEAUX_ORDRE = ("bruit", "groupe", "chunk", "politique", "pertinence", "evaluer")
DEFAULT_ABLATION_VARIANT = "fixed-1600"
DEFAULT_ABLATION_RUN = "47568637494"
DEFAULT_CONTEXTS_PATH = Path("data/eval/m3-repondre-contexts.json")
DEFAULT_EVALUER_CONTEXTS_PATH = Path("data/eval/m3-evaluer-contexts.json")
DEFAULT_QUESTIONS_M3_PATH = Path("data/questions-m3.json")
DEFAULT_IMPORTANCE_PATH = Path("data/eval/m4-chunk-importance.json")
DEFAULT_RELEVANCE_PATH = Path("data/eval/m5-relevance-scores.json")
SEUILS_PERTINENCE = (0.05, 0.08)
EVALUER_TOP_K = 3
EVALUER_SEUIL_PERTINENCE = 0.08
EVALUER_TRUNC_CHARS = 400
DEFAULT_ABLATION_OUT_DIR = Path("results/ablation")
DEFAULT_ABLATION_CACHE_PATH = Path(".cache/ablation-llm.json")


def _freeze_trace_segments(
    trace: dict[str, Any], label: str
) -> tuple[list[dict[str, Any]], str]:
    """Valide et fige les segments d'une trace (texte omis pour les segments chunk).

    Entrée : trace (dict) issu d'un fichier JSON de trace ; label (str) identifiant la trace.
    Comment : vérifie que la concaténation des segments égale prompt, copie id/type/source
    (et text hors chunk) et calcule le SHA-256 du prompt complet.
    Sortie : tuple (frozen_segments, prompt_sha256).
    Piège : lève ValueError si les segments ne reconstruisent pas prompt.
    """
    prompt = str(trace["prompt"])
    if "".join(str(seg["text"]) for seg in trace["segments"]) != prompt:
        raise ValueError(f"Segments incohérents avec prompt dans la trace de {label}.")
    frozen_segments: list[dict[str, Any]] = []
    for seg in trace["segments"]:
        entry_seg: dict[str, Any] = {
            "id": seg["id"],
            "type": seg["type"],
            "source": seg["source"],
        }
        if seg["type"] != "chunk":
            entry_seg["text"] = seg["text"]
        frozen_segments.append(entry_seg)
    return frozen_segments, hashlib.sha256(prompt.encode("utf-8")).hexdigest()


def _parse_call_number(stem: str) -> int:
    """Extrait le numéro d'appel entier d'un nom de trace (ex. 'm09-4' -> 4).

    Entrée : stem (str), nom de fichier sans extension.
    Comment : sépare sur le dernier '-' et convertit le suffixe en entier.
    Sortie : int >= 0.
    Piège : lève ValueError si le suffixe n'est pas un entier.
    """
    if "-" not in stem:
        raise ValueError(f"Nom de trace invalide (attendu <qid>-<appel>) : {stem!r}.")
    suffix = stem.rsplit("-", 1)[1]
    if not suffix.isdigit():
        raise ValueError(f"Numéro d'appel non entier dans le nom de trace : {stem!r}.")
    return int(suffix)


def freeze_contexts(
    traces_dir: Path,
    questions_path: Path,
    variant: str = DEFAULT_ABLATION_VARIANT,
    run: str = DEFAULT_ABLATION_RUN,
    node: str = "repondre",
) -> dict[str, Any]:
    """Fige les segments et empreintes des prompts repondre ou evaluer depuis les traces d'un run.

    Entrée : traces_dir (Path) contenant les traces JSON ; questions_path (Path) fixant
    les questions attendues ; variant (str) ; run (str) ; node ('repondre' ou 'evaluer').
    Comment : pour 'repondre', exige exactement 1 trace par question (clé qid). Pour
    'evaluer', exige au moins 1 trace par question, ordonne par qid puis numéro d'appel,
    extrait rang_evaluer et decision_m3 (parse_json_tolerant['assez']), clé = nom de
    fichier sans extension. Ignore les traces hors questions_path.
    Sortie : dict {"variant": str, "run": str, ("node": "evaluer",) "questions": {...}}.
    Piège : lève ValueError si node invalide, si une question manque ou si 'assez' est absent.
    """
    if node not in ("repondre", "evaluer"):
        raise ValueError(f"Noeud non supporté pour freeze : {node!r} (attendu 'repondre' ou 'evaluer').")

    traces_path = Path(traces_dir)
    questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))

    by_qid: dict[str, list[tuple[int, str, dict[str, Any]]]] = {}
    for trace_file in sorted(traces_path.glob("*.json")):
        trace = json.loads(trace_file.read_text(encoding="utf-8"))
        if trace.get("node") == node:
            qid = str(trace["qid"])
            stem = trace_file.stem
            call_num = _parse_call_number(stem) if node == "evaluer" else 0
            by_qid.setdefault(qid, []).append((call_num, stem, trace))

    if node == "repondre":
        frozen_questions: dict[str, dict[str, Any]] = {}
        for q in questions:
            qid = str(q["id"])
            matches = by_qid.get(qid, [])
            if len(matches) != 1:
                raise ValueError(
                    f"Attendu exactement 1 trace 'repondre' pour {qid}, trouvé {len(matches)}."
                )
            _, _, trace = matches[0]
            frozen_segments, prompt_sha256 = _freeze_trace_segments(trace, qid)
            frozen_questions[qid] = {
                "segments": frozen_segments,
                "prompt_sha256": prompt_sha256,
            }
        return {
            "variant": variant,
            "run": run,
            "questions": frozen_questions,
        }

    frozen_entries: dict[str, dict[str, Any]] = {}
    for q in sorted(questions, key=lambda item: str(item["id"])):
        qid = str(q["id"])
        matches = sorted(by_qid.get(qid, []), key=lambda item: (item[0], item[1]))
        if not matches:
            raise ValueError(f"Attendu au moins 1 trace 'evaluer' pour {qid}, trouvé 0.")
        for rang_evaluer, (_, stem, trace) in enumerate(matches, start=1):
            parsed = parse_json_tolerant(str(trace.get("response", "")))
            if parsed is None or "assez" not in parsed or not isinstance(parsed["assez"], bool):
                raise ValueError(
                    f"Champ booléen 'assez' absent de la réponse dans la trace {stem!r}."
                )
            frozen_segments, prompt_sha256 = _freeze_trace_segments(trace, stem)
            frozen_entries[stem] = {
                "qid": qid,
                "rang_evaluer": rang_evaluer,
                "segments": frozen_segments,
                "prompt_sha256": prompt_sha256,
                "decision_m3": parsed["assez"],
            }

    return {
        "variant": variant,
        "run": run,
        "node": "evaluer",
        "questions": frozen_entries,
    }


def rebuild_segments(
    entry: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
) -> list[dict[str, Any]]:
    """Reconstruit la liste complète des segments d'une question depuis l'entrée figée.

    Entrée : entry (dict) issu de contexts['questions'][qid] ; chunks_by_id (dict[str, dict])
    indexant les chunks par identifiant.
    Comment : reconstruit chaque segment 'chunk' via chunk_segment(chunks_by_id[source]) et
    chaque autre segment via make_segment avec son texte figé.
    Sortie : list[dict] de segments complets dans l'ordre d'origine.
    Piège : lève ValueError si un chunk référencé est absent de chunks_by_id.
    """
    rebuilt: list[dict[str, Any]] = []
    for seg in entry["segments"]:
        if seg["type"] == "chunk":
            chunk_id = str(seg["source"])
            if chunk_id not in chunks_by_id:
                raise ValueError(f"Chunk {chunk_id!r} absent de l'index.")
            rebuilt.append(chunk_segment(chunks_by_id[chunk_id]))
        else:
            rebuilt.append(
                make_segment(
                    str(seg["id"]),
                    str(seg["type"]),
                    str(seg["source"]),
                    str(seg["text"]),
                )
            )
    return rebuilt


def build_variants(qid: str, segments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Construit les variantes d'ablation d'une question dans l'ordre bruit, groupe, chunk.

    Entrée : qid (str) ; segments (list[dict]), segments complets du prompt repondre.
    Comment : génère rep-1 et rep-2 (niveau 'bruit', prompt complet, repetition 1 et 2),
    puis sans-chunks et sans-historique (niveau 'groupe', repetition 0), puis une variante
    sans-chunk-<chunk_id> par chunk dans l'ordre du contexte (niveau 'chunk', repetition 0).
    Sortie : list[dict] où chaque variante contient qid, variante, niveau, repetition,
    retires, prompt et tokens_est.
    """
    full_prompt, _ = assemble_prompt(segments)
    full_tokens = estimate_tokens(full_prompt)

    variants: list[dict[str, Any]] = [
        {
            "qid": qid,
            "variante": "rep-1",
            "niveau": "bruit",
            "repetition": 1,
            "retires": [],
            "prompt": full_prompt,
            "tokens_est": full_tokens,
        },
        {
            "qid": qid,
            "variante": "rep-2",
            "niveau": "bruit",
            "repetition": 2,
            "retires": [],
            "prompt": full_prompt,
            "tokens_est": full_tokens,
        },
    ]

    no_chunks = [seg for seg in segments if seg["type"] != "chunk"]
    no_chunks_prompt, _ = assemble_prompt(no_chunks)
    variants.append(
        {
            "qid": qid,
            "variante": "sans-chunks",
            "niveau": "groupe",
            "repetition": 0,
            "retires": [str(seg["id"]) for seg in segments if seg["type"] == "chunk"],
            "prompt": no_chunks_prompt,
            "tokens_est": estimate_tokens(no_chunks_prompt),
        }
    )

    no_history = [seg for seg in segments if seg["type"] != "history"]
    no_history_prompt, _ = assemble_prompt(no_history)
    variants.append(
        {
            "qid": qid,
            "variante": "sans-historique",
            "niveau": "groupe",
            "repetition": 0,
            "retires": [str(seg["id"]) for seg in segments if seg["type"] == "history"],
            "prompt": no_history_prompt,
            "tokens_est": estimate_tokens(no_history_prompt),
        }
    )

    for idx, seg in enumerate(segments):
        if seg["type"] != "chunk":
            continue
        kept = [s for j, s in enumerate(segments) if j != idx]
        prompt, _ = assemble_prompt(kept)
        variants.append(
            {
                "qid": qid,
                "variante": f"sans-chunk-{seg['source']}",
                "niveau": "chunk",
                "repetition": 0,
                "retires": [str(seg["id"])],
                "prompt": prompt,
                "tokens_est": estimate_tokens(prompt),
            }
        )

    return variants


def _build_kept_id_variants(
    qid: str,
    segments: list[dict[str, Any]],
    policies: Sequence[tuple[str, set[str]]],
    niveau: str,
) -> list[dict[str, Any]]:
    """Construit les variantes rep-1/rep-2 d'un niveau à partir d'ensembles de chunk_id gardés.

    Entrée : qid (str) ; segments (list[dict]) dans l'ordre d'origine ; policies (séquence de
    couples (nom, kept_ids)) ; niveau (str, ex. 'politique' ou 'pertinence').
    Comment : conserve tous les segments non-chunk et les chunks dans kept_ids en gardant l'ordre
    d'origine, assemble le prompt, estime les tokens et émet rep-1 puis rep-2.
    Sortie : list[dict] de 2 * len(policies) variantes.
    """
    variants: list[dict[str, Any]] = []
    for policy_name, kept_ids in policies:
        kept_segments = [
            seg
            for seg in segments
            if seg["type"] != "chunk" or str(seg["source"]) in kept_ids
        ]
        retired = [
            str(seg["id"])
            for seg in segments
            if seg["type"] == "chunk" and str(seg["source"]) not in kept_ids
        ]
        prompt, _ = assemble_prompt(kept_segments)
        tokens_est = estimate_tokens(prompt)
        for rep in (1, 2):
            variants.append(
                {
                    "qid": qid,
                    "variante": f"{policy_name}-rep-{rep}",
                    "niveau": niveau,
                    "repetition": rep,
                    "retires": list(retired),
                    "prompt": prompt,
                    "tokens_est": tokens_est,
                }
            )
    return variants


def build_policy_variants(
    qid: str,
    segments: list[dict[str, Any]],
    importance_q: dict[str, Any],
) -> list[dict[str, Any]]:
    """Construit les 6 variantes de politique de contexte (top-3, top-5, oracle × 2 répétitions).

    Entrée : qid (str) ; segments (list[dict]), segments complets du prompt repondre dans l'ordre
    d'origine ; importance_q (dict), entrée questions[qid] issue de m4-chunk-importance.json.
    Comment : vérifie la bijection entre les chunk_id du contexte et importance_q['chunks'],
    sélectionne pour top-k (k=3, 5) les k premiers chunks non-distracteurs plus le distracteur
    s'il existe, et pour oracle les chunks avec delta < 0 (0 chunk permis), en conservant tous
    les segments non-chunk et l'ordre d'origine ; génère rep-1 et rep-2 par politique.
    Sortie : list[dict] de 6 variantes (top-3-rep-1..oracle-rep-2) avec niveau='politique'.
    Piège : lève ValueError si un chunk_id manque dans le contexte ou dans importance_q['chunks'].
    """
    ctx_chunk_ids = [str(seg["source"]) for seg in segments if seg["type"] == "chunk"]
    imp_by_id = {str(item["chunk_id"]): item for item in importance_q["chunks"]}

    missing_in_imp = sorted(set(ctx_chunk_ids) - set(imp_by_id))
    missing_in_ctx = sorted(set(imp_by_id) - set(ctx_chunk_ids))
    if missing_in_imp or missing_in_ctx:
        raise ValueError(
            f"Chunks incohérents pour {qid} : absents d'importance={missing_in_imp}, "
            f"absents du contexte={missing_in_ctx}."
        )

    non_distractors = [cid for cid in ctx_chunk_ids if not imp_by_id[cid]["distracteur"]]
    distractors = {cid for cid in ctx_chunk_ids if imp_by_id[cid]["distracteur"]}

    policies: tuple[tuple[str, set[str]], ...] = (
        ("top-3", set(non_distractors[:3]) | distractors),
        ("top-5", set(non_distractors[:5]) | distractors),
        ("oracle", {cid for cid in ctx_chunk_ids if imp_by_id[cid]["delta"] < 0}),
    )
    return _build_kept_id_variants(qid, segments, policies, "politique")


def build_relevance_variants(
    qid: str,
    segments: list[dict[str, Any]],
    relevance_q: dict[str, Any],
    seuils: Sequence[float] = SEUILS_PERTINENCE,
) -> list[dict[str, Any]]:
    """Construit les variantes d'élagage par pertinence (seuils × 2 répétitions).

    Entrée : qid (str) ; segments (list[dict]), segments complets du prompt repondre dans l'ordre
    d'origine ; relevance_q (dict), entrée questions[qid] issue de m5-relevance-scores.json ;
    seuils (Sequence[float], défaut SEUILS_PERTINENCE = (0.05, 0.08)).
    Comment : vérifie que la liste ordonnée des chunk_id de relevance_q['chunks'] est égale à
    celle du contexte, calcule max(score_question) sur les chunks non-distracteurs, garde tout
    distracteur et tout non-distracteur tel que score_question - max >= -seuil, en conservant
    tous les segments non-chunk et l'ordre d'origine ; génère rep-1 et rep-2 par seuil.
    Sortie : list[dict] de variantes (pert-05-rep-1..pert-08-rep-2) avec niveau='pertinence'.
    Piège : lève ValueError si la liste ordonnée des chunk_id diffère de celle du contexte.
    """
    ctx_chunk_ids = [str(seg["source"]) for seg in segments if seg["type"] == "chunk"]
    rel_chunks = relevance_q["chunks"]
    rel_chunk_ids = [str(item["chunk_id"]) for item in rel_chunks]
    if ctx_chunk_ids != rel_chunk_ids:
        raise ValueError(
            f"Chunks incohérents pour {qid} : contexte={ctx_chunk_ids}, relevance={rel_chunk_ids}."
        )

    non_dist_scores = [
        float(item["score_question"]) for item in rel_chunks if not item["distracteur"]
    ]
    max_score = max(non_dist_scores) if non_dist_scores else 0.0

    policies: list[tuple[str, set[str]]] = []
    for seuil in seuils:
        kept_ids = {
            str(item["chunk_id"])
            for item in rel_chunks
            if item["distracteur"] or (float(item["score_question"]) - max_score >= -seuil)
        }
        policies.append((f"pert-{round(seuil * 100):02d}", kept_ids))
    return _build_kept_id_variants(qid, segments, policies, "pertinence")


def _truncate_chunk_segment(seg: dict[str, Any], limit: int = EVALUER_TRUNC_CHARS) -> dict[str, Any]:
    """Tronque le corps d'un segment chunk à limit caractères en conservant en-tête et fin."""
    text = str(seg["text"])
    nl = text.find("\n")
    header = text[: nl + 1] if nl != -1 else ""
    rest = text[nl + 1 :] if nl != -1 else text
    suffix = "\n\n" if rest.endswith("\n\n") else ""
    body = rest[:-2] if suffix else rest
    truncated = f"{header}{body[:limit]}{suffix}"
    return make_segment(str(seg["id"]), "chunk", str(seg["source"]), truncated)


def build_evaluer_variants(
    key: str,
    segments: list[dict[str, Any]],
    importance_q: dict[str, Any],
    relevance_q: dict[str, Any],
) -> list[dict[str, Any]]:
    """Construit les 8 variantes de politique pour un contexte evaluer (4 politiques × 2 répétitions).

    Entrée : key (str, ex. 'm09-2') ; segments (list[dict]), segments complets du prompt evaluer
    dans l'ordre d'origine ; importance_q (dict) issu de m4-chunk-importance.json ; relevance_q
    (dict) issu de m5-relevance-scores.json.
    Comment : vérifie que chaque chunk_id du contexte figure dans importance_q et relevance_q,
    construit ev-complet, ev-top3 (3 premiers non-distracteurs + distracteur), ev-pert08
    (distracteur + non-distracteurs avec score_question - max_contexte >= -0,08) et ev-tronc400
    (corps de chaque chunk coupé à 400 caractères avec en-tête et \\n\\n inchangés, retires=[]),
    en conservant les segments hors chunk et l'ordre d'origine, chacune en rep-1 et rep-2.
    Sortie : list[dict] de 8 variantes avec niveau='evaluer' et qid=key.
    Piège : lève ValueError si un chunk du contexte manque dans importance_q ou relevance_q.
    """
    ctx_chunk_ids = [str(seg["source"]) for seg in segments if seg["type"] == "chunk"]
    imp_by_id = {str(item["chunk_id"]): item for item in importance_q["chunks"]}
    rel_by_id = {str(item["chunk_id"]): item for item in relevance_q["chunks"]}

    missing_imp = sorted(set(ctx_chunk_ids) - set(imp_by_id))
    missing_rel = sorted(set(ctx_chunk_ids) - set(rel_by_id))
    if missing_imp or missing_rel:
        raise ValueError(
            f"Chunks incohérents pour {key} : absents d'importance={missing_imp}, "
            f"absents de relevance={missing_rel}."
        )

    non_distractors = [cid for cid in ctx_chunk_ids if not imp_by_id[cid]["distracteur"]]
    distractors = {cid for cid in ctx_chunk_ids if imp_by_id[cid]["distracteur"]}
    non_dist_scores = [
        float(rel_by_id[cid]["score_question"])
        for cid in ctx_chunk_ids
        if not imp_by_id[cid]["distracteur"]
    ]
    max_score = max(non_dist_scores) if non_dist_scores else 0.0

    kept_pert08 = {
        cid
        for cid in ctx_chunk_ids
        if imp_by_id[cid]["distracteur"]
        or (float(rel_by_id[cid]["score_question"]) - max_score >= -EVALUER_SEUIL_PERTINENCE)
    }
    policies: tuple[tuple[str, set[str]], ...] = (
        ("ev-complet", set(ctx_chunk_ids)),
        ("ev-top3", set(non_distractors[:EVALUER_TOP_K]) | distractors),
        ("ev-pert08", kept_pert08),
    )
    variants = _build_kept_id_variants(key, segments, policies, "evaluer")

    trunc_segments = [
        _truncate_chunk_segment(seg) if seg["type"] == "chunk" else seg
        for seg in segments
    ]
    trunc_prompt, _ = assemble_prompt(trunc_segments)
    trunc_tokens = estimate_tokens(trunc_prompt)
    for rep in (1, 2):
        variants.append(
            {
                "qid": key,
                "variante": f"ev-tronc400-rep-{rep}",
                "niveau": "evaluer",
                "repetition": rep,
                "retires": [],
                "prompt": trunc_prompt,
                "tokens_est": trunc_tokens,
            }
        )
    return variants


def _parse_evaluer_response(raw_text: str) -> tuple[bool | None, bool]:
    """Extrait le booléen assez d'une réponse evaluer ou signale une erreur de parsing."""
    parsed = parse_json_tolerant(raw_text)
    if parsed is None or "assez" not in parsed or not isinstance(parsed["assez"], bool):
        return None, True
    return parsed["assez"], False


def _parse_ablation_response(raw_text: str) -> tuple[str, list[str], bool]:
    """Extrait reponse et sources via parse_json_tolerant avec repli texte brut."""
    parsed = parse_json_tolerant(raw_text)
    if parsed is None:
        return raw_text, [], True
    reponse = str(parsed.get("reponse", "")).strip() or raw_text
    raw_sources = parsed.get("sources")
    sources = [str(s) for s in raw_sources] if isinstance(raw_sources, list) else []
    return reponse, sources, False


def run_ablation(
    contexts_path: Path = DEFAULT_CONTEXTS_PATH,
    questions_path: Path = DEFAULT_QUESTIONS_M3_PATH,
    out_dir: Path = DEFAULT_ABLATION_OUT_DIR,
    cache_path: Path = DEFAULT_ABLATION_CACHE_PATH,
    max_calls: int = DEFAULT_MAX_CALLS,
    deadline_seconds: float = DEFAULT_DEADLINE_SECONDS,
    niveaux: Sequence[str] = NIVEAUX_M4,
    llm: FakeLLM | None = None,
    send: Callable[[str, str, bytes | None], Reponse] | None = None,
    env: dict[str, str] | None = None,
    clock: Callable[[], float] | None = None,
    sleep: Callable[[float], None] | None = None,
    pages_path: Path = DEFAULT_PAGES_PATH,
    importance_path: Path = DEFAULT_IMPORTANCE_PATH,
    relevance_path: Path = DEFAULT_RELEVANCE_PATH,
    evaluer_contexts_path: Path = DEFAULT_EVALUER_CONTEXTS_PATH,
) -> int:
    """Rejoue les variantes d'ablation des prompts repondre ou evaluer avec cache et budget.

    Entrée : contexts_path, questions_path, out_dir, cache_path (Path) ; max_calls (int) ;
    deadline_seconds (float) ; niveaux (séquence parmi bruit, groupe, chunk, politique, pertinence,
    evaluer) ; llm, send, env, clock, sleep (injectables sans réseau) ; pages_path, importance_path,
    relevance_path, evaluer_contexts_path (Path).
    Comment : 1) reconstruit et vérifie le SHA-256 des prompts complets (repondre si des niveaux
    repondre sont demandés, et toutes les entrées evaluer si 'evaluer' est demandé) avant tout
    appel ; 2) ajoute les variantes demandées (rang_evaluer 1 ou 2 pour evaluer, ordonnées par
    clé d'entrée) ; 3) compte les variantes absentes du cache et refuse (code 2) si budget
    dépassé ; 4) exécute avec un CachedLLMClient par valeur de repetition partageant le même cache
    disque et un plafond global ; 5) écrit ablation-answers.jsonl et summary.json.
    Sortie : code entier (0 fini, 2 budget refusé, 3 DeadlineReached, MaxCallsReached ou
    LLMCallError de classe 'retry_epuise') ; summary.json contient la clé 'arret' (None,
    'echeance', 'plafond' ou 'retry_epuise HTTP <status>').
    Piège : lève ValueError avant tout appel si une empreinte SHA-256 diverge ou niveau invalide ;
    laisse remonter LLMCallError pour les classes 'fatale' et 'inconnue' (échec bruyant).
    """
    invalid_levels = [niv for niv in niveaux if niv not in NIVEAUX_ORDRE]
    if invalid_levels:
        raise ValueError(f"Niveaux invalides : {invalid_levels!r} (attendu : {NIVEAUX_ORDRE}).")
    selected_niveaux = [niv for niv in NIVEAUX_ORDRE if niv in niveaux]

    needs_repondre = any(niv != "evaluer" for niv in selected_niveaux)
    needs_evaluer = "evaluer" in selected_niveaux

    pages = load_pages(Path(pages_path))
    chunks_cache_by_variant: dict[str, dict[str, dict[str, Any]]] = {}

    def _get_chunks_by_id(variant_name: str) -> dict[str, dict[str, Any]]:
        if variant_name not in chunks_cache_by_variant:
            chunks_cache_by_variant[variant_name] = {
                c["id"]: c for c in make_chunks(pages, variant_name)
            }
        return chunks_cache_by_variant[variant_name]

    importance_data: dict[str, Any] | None = None
    relevance_data: dict[str, Any] | None = None

    def _get_importance() -> dict[str, dict[str, Any]]:
        nonlocal importance_data
        if importance_data is None:
            importance_data = json.loads(Path(importance_path).read_text(encoding="utf-8"))
        return importance_data["questions"]

    def _get_relevance() -> dict[str, dict[str, Any]]:
        nonlocal relevance_data
        if relevance_data is None:
            relevance_data = json.loads(Path(relevance_path).read_text(encoding="utf-8"))
        return relevance_data["questions"]

    ordered_qids: list[str] = []
    variants_by_qid: dict[str, list[dict[str, Any]]] = {}
    if needs_repondre:
        contexts = json.loads(Path(contexts_path).read_text(encoding="utf-8"))
        questions = json.loads(Path(questions_path).read_text(encoding="utf-8"))
        chunks_by_id = _get_chunks_by_id(str(contexts["variant"]))
        segments_by_qid: dict[str, list[dict[str, Any]]] = {}
        for q in questions:
            qid = str(q["id"])
            if qid not in contexts["questions"]:
                raise ValueError(f"Contexte figé manquant pour la question {qid}.")
            entry = contexts["questions"][qid]
            segs = rebuild_segments(entry, chunks_by_id)
            full_prompt, _ = assemble_prompt(segs)
            actual_sha = hashlib.sha256(full_prompt.encode("utf-8")).hexdigest()
            if actual_sha != entry["prompt_sha256"]:
                raise ValueError(
                    f"Empreinte SHA-256 invalide pour {qid} : {actual_sha} != {entry['prompt_sha256']}."
                )
            segments_by_qid[qid] = segs
            variants_by_qid[qid] = build_variants(qid, segs)

        if "politique" in selected_niveaux:
            imp_questions = _get_importance()
            for q in questions:
                qid = str(q["id"])
                if qid not in imp_questions:
                    raise ValueError(f"Importance par chunk manquante pour la question {qid}.")
                variants_by_qid[qid].extend(
                    build_policy_variants(qid, segments_by_qid[qid], imp_questions[qid])
                )

        if "pertinence" in selected_niveaux:
            rel_questions = _get_relevance()
            for q in questions:
                qid = str(q["id"])
                if qid not in rel_questions:
                    raise ValueError(f"Scores de pertinence manquants pour la question {qid}.")
                variants_by_qid[qid].extend(
                    build_relevance_variants(qid, segments_by_qid[qid], rel_questions[qid])
                )
        ordered_qids = sorted(str(q["id"]) for q in questions)

    evaluer_variants_by_key: dict[str, list[dict[str, Any]]] = {}
    evaluer_meta: dict[str, tuple[str, int]] = {}
    if needs_evaluer:
        eval_contexts = json.loads(Path(evaluer_contexts_path).read_text(encoding="utf-8"))
        eval_chunks_by_id = _get_chunks_by_id(str(eval_contexts["variant"]))
        imp_questions = _get_importance()
        rel_questions = _get_relevance()
        for key, entry in eval_contexts["questions"].items():
            segs = rebuild_segments(entry, eval_chunks_by_id)
            full_prompt, _ = assemble_prompt(segs)
            actual_sha = hashlib.sha256(full_prompt.encode("utf-8")).hexdigest()
            if actual_sha != entry["prompt_sha256"]:
                raise ValueError(
                    f"Empreinte SHA-256 invalide pour {key} : {actual_sha} != {entry['prompt_sha256']}."
                )
            rang_evaluer = int(entry["rang_evaluer"])
            if rang_evaluer not in (1, 2):
                continue
            qid_m3 = str(entry["qid"])
            if qid_m3 not in imp_questions:
                raise ValueError(f"Importance par chunk manquante pour la question {qid_m3}.")
            if qid_m3 not in rel_questions:
                raise ValueError(f"Scores de pertinence manquants pour la question {qid_m3}.")
            evaluer_meta[key] = (qid_m3, rang_evaluer)
            evaluer_variants_by_key[key] = build_evaluer_variants(
                key, segs, imp_questions[qid_m3], rel_questions[qid_m3]
            )

    ordered_variants: list[dict[str, Any]] = []
    for niv in selected_niveaux:
        if niv == "evaluer":
            for key in sorted(evaluer_variants_by_key):
                ordered_variants.extend(evaluer_variants_by_key[key])
        else:
            for qid in ordered_qids:
                ordered_variants.extend(v for v in variants_by_qid[qid] if v["niveau"] == niv)

    resolved_cache = Path(cache_path)
    existing_cache = load_llm_cache(resolved_cache)
    reps_used = sorted({int(v["repetition"]) for v in ordered_variants})
    params_by_rep = {
        r: build_llm_params({**AGENT_LLM, "repetition": r} if r > 0 else AGENT_LLM)
        for r in reps_used
    }
    uncached_count = sum(
        1
        for v in ordered_variants
        if compute_llm_cache_key(
            AGENT_LLM["provider"],
            AGENT_LLM["model"],
            params_by_rep[int(v["repetition"])],
            v["prompt"],
        )
        not in existing_cache
    )
    print_budget_plan(uncached_count, max_calls)
    if not check_llm_budget(uncached_count, max_calls):
        print("Refus : appels prévus > --max-calls. Aucun appel envoyé.")
        return 2

    clk = clock or time.monotonic
    deadline = clk() + deadline_seconds if deadline_seconds is not None else None
    clients: dict[int, CachedLLMClient] = {}
    for r in reps_used:
        cfg = {**AGENT_LLM, "repetition": r} if r > 0 else dict(AGENT_LLM)
        client = CachedLLMClient(
            config=cfg,
            cache_path=resolved_cache,
            max_calls=max_calls,
            deadline=deadline,
            clock=clk,
            sleep=sleep,
            send=send,
            env=env,
            fake_llm=llm,
        )
        client.cache = existing_cache
        clients[r] = client

    out_path = Path(out_dir)
    out_path.mkdir(parents=True, exist_ok=True)
    answers_path = out_path / "ablation-answers.jsonl"

    total_by_level = {
        niv: sum(1 for v in ordered_variants if v["niveau"] == niv) for niv in selected_niveaux
    }
    done_by_level = {niv: 0 for niv in selected_niveaux}
    done_count = 0
    exit_code = 0
    arret: str | None = None
    last_real_call: float | None = None

    try:
        with open(answers_path, "w", encoding="utf-8") as handle:
            for v in ordered_variants:
                rep_val = int(v["repetition"])
                client = clients[rep_val]
                other_calls = sum(
                    c.calls_made for r_key, c in clients.items() if r_key != rep_val
                )
                client.max_calls = max(0, max_calls - other_calls)
                client._last_real_call = last_real_call
                try:
                    res = client.generate(v["prompt"])
                except DeadlineReached:
                    exit_code = 3
                    arret = "echeance"
                    break
                except MaxCallsReached:
                    exit_code = 3
                    arret = "plafond"
                    break
                except LLMCallError as exc:
                    if exc.classe != "retry_epuise":
                        raise
                    exit_code = 3
                    arret = f"retry_epuise HTTP {exc.status}"
                    break
                last_real_call = client._last_real_call

                if v["niveau"] == "evaluer":
                    assez, parse_error = _parse_evaluer_response(res.text)
                    qid_m3, rang_evaluer = evaluer_meta[v["qid"]]
                    row = {
                        "qid": v["qid"],
                        "qid_m3": qid_m3,
                        "rang_evaluer": rang_evaluer,
                        "variante": v["variante"],
                        "niveau": v["niveau"],
                        "repetition": rep_val,
                        "retires": v["retires"],
                        "tokens_est": v["tokens_est"],
                        "reponse": res.text,
                        "sources": [],
                        "parse_error": parse_error,
                        "assez": assez,
                        "from_cache": res.from_cache,
                    }
                else:
                    reponse, sources, parse_error = _parse_ablation_response(res.text)
                    row = {
                        "qid": v["qid"],
                        "variante": v["variante"],
                        "niveau": v["niveau"],
                        "repetition": rep_val,
                        "retires": v["retires"],
                        "tokens_est": v["tokens_est"],
                        "reponse": reponse,
                        "sources": sources,
                        "parse_error": parse_error,
                        "from_cache": res.from_cache,
                    }
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                done_count += 1
                done_by_level[v["niveau"]] += 1
    finally:
        calls_made = sum(c.calls_made for c in clients.values())
        cache_hits = sum(c.cache_hits for c in clients.values())
        tokens = {
            "prompt_tokens": sum(c.total_usage["prompt_tokens"] for c in clients.values()),
            "output_tokens": sum(c.total_usage["output_tokens"] for c in clients.values()),
            "total": sum(c.total_usage["total"] for c in clients.values()),
        }
        par_niveau = {
            niv: {
                "total": total_by_level[niv],
                "faites": done_by_level[niv],
                "restantes": max(0, total_by_level[niv] - done_by_level[niv]),
            }
            for niv in selected_niveaux
        }
        summary = {
            "calls_made": calls_made,
            "cache_hits": cache_hits,
            "variantes_total": len(ordered_variants),
            "variantes_faites": done_count,
            "variantes_restantes": max(0, len(ordered_variants) - done_count),
            "arret": arret,
            "par_niveau": par_niveau,
            "tokens": tokens,
        }
        (out_path / "summary.json").write_text(
            json.dumps(summary, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return exit_code


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les sous-commandes CLI freeze et run de lab.ablation."""
    parser = argparse.ArgumentParser(description="Moteur d'ablation du prompt repondre (M4a).")
    sub = parser.add_subparsers(dest="command", required=True)

    p_freeze = sub.add_parser("freeze", help="Fige les contextes repondre ou evaluer depuis des traces.")
    p_freeze.add_argument("--traces", type=Path, required=True)
    p_freeze.add_argument("--out", type=Path, required=True)
    p_freeze.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_M3_PATH)
    p_freeze.add_argument("--node", default="repondre", choices=["repondre", "evaluer"])

    p_run = sub.add_parser("run", help="Exécute les ablations avec cache et budget.")
    p_run.add_argument("--max-calls", type=int, default=DEFAULT_MAX_CALLS)
    p_run.add_argument("--deadline-seconds", type=float, default=DEFAULT_DEADLINE_SECONDS)
    p_run.add_argument("--out", type=Path, default=DEFAULT_ABLATION_OUT_DIR)
    p_run.add_argument("--cache", type=Path, default=DEFAULT_ABLATION_CACHE_PATH)
    p_run.add_argument("--niveaux", default=",".join(NIVEAUX_M4))
    p_run.add_argument("--contexts", type=Path, default=DEFAULT_CONTEXTS_PATH)
    p_run.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_M3_PATH)
    p_run.add_argument("--importance", type=Path, default=DEFAULT_IMPORTANCE_PATH)
    p_run.add_argument("--relevance", type=Path, default=DEFAULT_RELEVANCE_PATH)
    p_run.add_argument("--evaluer-contexts", type=Path, default=DEFAULT_EVALUER_CONTEXTS_PATH)

    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.ablation.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : exécute 'freeze' (refuse d'écraser --out existant avec code 1) ou 'run'
    en analysant --niveaux séparés par des virgules.
    Sortie : code de sortie entier (0, 1, 2 ou 3).
    """
    args = _parse_args(argv)
    if args.command == "freeze":
        out_path = Path(args.out)
        if out_path.exists():
            print(f"Refus : le fichier {out_path} existe déjà.", file=sys.stderr)
            return 1
        frozen = freeze_contexts(args.traces, args.questions, node=args.node)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps(frozen, ensure_ascii=False, indent=2), encoding="utf-8")
        return 0

    niveaux = tuple(part.strip() for part in args.niveaux.split(",") if part.strip())
    return run_ablation(
        contexts_path=args.contexts,
        questions_path=args.questions,
        out_dir=args.out,
        cache_path=args.cache,
        max_calls=args.max_calls,
        deadline_seconds=args.deadline_seconds,
        niveaux=niveaux,
        env=os.environ,
        importance_path=args.importance,
        relevance_path=args.relevance,
        evaluer_contexts_path=args.evaluer_contexts,
    )


if __name__ == "__main__":
    sys.exit(main())
