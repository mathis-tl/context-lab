"""Graphe LangGraph de l'agent RAG à 4 étapes avec trace par appel (M2)."""

from __future__ import annotations

import json
import math
import re
from collections.abc import Sequence
from pathlib import Path
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from agent.config import AGENT_K, MAX_TOURS, POLITIQUES_CONTEXTE, SEUIL_PERT_EVALUER
from agent.llm import CachedLLMClient, LLMCallError
from agent.trace import assemble_prompt, make_segment, write_trace
from rag.embeddings import FakeEmbedder, FastembedEmbedder, embed_in_batches
from rag.store import search


class AgentState(TypedDict):
    """État partagé circulant entre les nœuds du graphe LangGraph."""

    qid: str
    question: str
    requete: str
    chunks: list[dict[str, Any]]
    outils: list[dict[str, Any]]
    action: str | None
    tool_page: int | None
    assez: bool
    repondu: bool
    tours: int
    reponse: str
    sources: list[str]
    history: list[str]
    call_index: int
    trace_ids: list[str]
    usage_total: dict[str, int]
    distractor: dict[str, Any] | None
    distracteur_traite: bool
    distracteur_deja_recupere: bool


def parse_json_tolerant(text: str) -> dict[str, Any] | None:
    """Analyse une réponse texte supposée contenir un objet JSON, avec tolérance.

    Entrée : text (str), sortie brute du LLM (peut contenir des clôtures ```json ou du texte).
    Comment : retire les clôtures markdown ```json ... ```, tente json.loads, puis en cas
    d'échec cherche la première accolade '{' et la dernière '}' pour extraire l'objet.
    Sortie : dict si un objet JSON valide est trouvé, sinon None.
    """
    cleaned = text.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)\s*```", cleaned, flags=re.DOTALL | re.IGNORECASE)
    if fence:
        cleaned = fence.group(1).strip()
    for candidate in (cleaned,):
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(cleaned[start : end + 1])
            if isinstance(obj, dict):
                return obj
        except ValueError:
            pass
    return None


def _add_usage(total: dict[str, int], usage: dict[str, int] | None) -> dict[str, int]:
    """Additionne les compteurs d'usage d'un appel réel au total de la question."""
    out = dict(total)
    if usage:
        out["prompt_tokens"] = out.get("prompt_tokens", 0) + usage.get("prompt_tokens", 0)
        out["output_tokens"] = out.get("output_tokens", 0) + usage.get("output_tokens", 0)
        out["total"] = out.get("total", 0) + usage.get("total", 0)
    return out


def chunk_segment(c: dict[str, Any]) -> dict[str, Any]:
    """Construit le segment formaté d'un chunk pour les prompts de l'agent.

    Entrée : c (dict) contenant id, page_start, page_end et text.
    Comment : préfixe le texte du chunk par son en-tête [Chunk <id> | pages <début>-<fin>]
    suivi d'un saut de ligne, puis délègue à make_segment avec le type 'chunk'.
    Sortie : dict segment {id, type, source, text, n_tokens_est}.
    """
    cid = str(c["id"])
    header = f"[Chunk {cid} | pages {c['page_start']}-{c['page_end']}]\n"
    return make_segment(f"chunk-{cid}", "chunk", cid, f"{header}{c['text']}\n\n")


def _context_segments(state: AgentState) -> list[dict[str, Any]]:
    """Construit les segments chunk, tool_output et history depuis l'état courant."""
    segs: list[dict[str, Any]] = [chunk_segment(c) for c in state["chunks"]]
    for idx, outil in enumerate(state["outils"], start=1):
        page_num = outil["page"]
        segs.append(
            make_segment(
                f"tool-{idx}",
                "tool_output",
                f"page:{page_num}",
                f"[Page {page_num}]\n{outil['text']}\n\n",
            )
        )
    if state["history"]:
        hist_text = "Historique des recherches :\n" + "\n".join(state["history"]) + "\n\n"
        segs.append(make_segment("history-1", "history", "agent_history", hist_text))
    return segs


def _cosine_sim(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Calcule la similarité cosinus bornée dans [-1, 1] entre deux vecteurs.

    Entrée : vec_a, vec_b (Sequence[float]) non vides et de même dimension.
    Comment : divise le produit scalaire par le produit des normes L2 et borne à [-1, 1].
    Sortie : float dans [-1.0, 1.0].
    Piège : lève ValueError si un vecteur est vide, nul ou de dimension différente.
    """
    if not vec_a or len(vec_a) != len(vec_b):
        raise ValueError("Les vecteurs doivent être non vides et de même dimension.")
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        raise ValueError("Vecteur nul impossible à comparer par cosinus.")
    score = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, score))


def filtre_pertinence(
    chunk_ids: Sequence[str],
    scores: dict[str, float],
    distractor_id: str | None,
    seuil: float,
) -> list[str]:
    """Filtre les identifiants de chunks selon leur score relatif au meilleur non-distracteur.

    Entrée : chunk_ids (Sequence[str]) dans l'ordre d'origine ; scores (dict[str, float])
    indexé par chunk_id ; distractor_id (str | None) ; seuil (float, ex. 0.08).
    Comment : vérifie la présence de tous les identifiants dans scores, calcule max_score
    sur les non-distracteurs, puis garde dans l'ordre d'origine distractor_id et tout
    non-distracteur tel que score - max_score >= -seuil. S'il n'y a aucun non-distracteur,
    conserve tous les identifiants. Exemple : avec max=0.80 et seuil=0.08, 0.75 reste, 0.60 sort.
    Sortie : list[str] des chunk_id conservés dans l'ordre initial.
    Piège : lève ValueError si un identifiant de chunk_ids manque dans scores.
    """
    missing = [cid for cid in chunk_ids if cid not in scores]
    if missing:
        raise ValueError(f"Scores manquants pour les chunks : {missing}.")
    if not chunk_ids:
        return []
    non_dist_scores = [float(scores[cid]) for cid in chunk_ids if cid != distractor_id]
    if not non_dist_scores:
        return list(chunk_ids)
    max_score = max(non_dist_scores)
    return [
        cid
        for cid in chunk_ids
        if cid == distractor_id or (float(scores[cid]) - max_score >= -seuil)
    ]


def scores_question(
    question: str,
    chunks: Sequence[dict[str, Any]],
    embedder: FakeEmbedder | FastembedEmbedder,
    vector_cache: dict[str, list[float]] | None = None,
) -> dict[str, float]:
    """Calcule la similarité cosinus entre la question et chaque chunk via l'embedder.

    Entrée : question (str) ; chunks (Sequence[dict]) portant id et embed_text ;
    embedder (FakeEmbedder | FastembedEmbedder) ; vector_cache (dict optionnel).
    Comment : vectorise la question via embed_in_batches/embed_queries (préfixe query_prefix)
    et les embed_text des chunks via embed_in_batches/embed_documents (préfixe doc_prefix),
    puis calcule _cosine_sim pour chaque chunk.
    Sortie : dict[str, float] associant chaque str(chunk["id"]) à son score cosinus.
    """
    if not chunks:
        return {}
    query_prefix = getattr(embedder, "query_prefix", "")
    doc_prefix = getattr(embedder, "doc_prefix", "")
    q_vecs, _ = embed_in_batches(
        [question],
        embedder,
        cache=vector_cache,
        prefix=query_prefix,
        embed_fn=embedder.embed_queries,
    )
    c_vecs, _ = embed_in_batches(
        [str(c["embed_text"]) for c in chunks],
        embedder,
        cache=vector_cache,
        prefix=doc_prefix,
        embed_fn=embedder.embed_documents,
    )
    q_vec = q_vecs[0]
    return {str(c["id"]): _cosine_sim(q_vec, c_vec) for c, c_vec in zip(chunks, c_vecs, strict=True)}


def _call_json_with_retry(
    llm: CachedLLMClient,
    traces_dir: Path,
    state: AgentState,
    node: str,
    segments: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, str, int, list[str], dict[str, int]]:
    """Appelle le LLM avec 1 nouvel essai si le JSON est illisible, et trace chaque appel."""
    prompt, segs = assemble_prompt(segments)
    call_idx = state["call_index"]
    trace_ids = list(state["trace_ids"])
    usage_total = dict(state["usage_total"])
    last_text = ""

    for attempt in range(2):
        try:
            res = llm.generate(prompt)
        except LLMCallError as exc:
            call_idx += 1
            write_trace(
                traces_dir=traces_dir,
                qid=state["qid"],
                call_idx=call_idx,
                node=node,
                prompt=prompt,
                segments=segs,
                response="",
                usage=None,
                from_cache=False,
                parse_error=False,
                error={
                    "status": exc.status,
                    "essais": exc.essais,
                    "classe": exc.classe,
                    "corps": exc.corps,
                },
            )
            raise
        call_idx += 1
        last_text = res.text
        parsed = parse_json_tolerant(res.text)
        usage_total = _add_usage(usage_total, res.usage)
        tid, _ = write_trace(
            traces_dir=traces_dir,
            qid=state["qid"],
            call_idx=call_idx,
            node=node,
            prompt=prompt,
            segments=segs,
            response=res.text,
            usage=res.usage,
            from_cache=res.from_cache,
            parse_error=(parsed is None),
        )
        trace_ids.append(tid)
        if parsed is not None:
            return parsed, last_text, call_idx, trace_ids, usage_total
        if attempt == 0:
            retry_seg = make_segment(
                "sys-retry",
                "system",
                "retry_instruction",
                "\nRéponds STRICTEMENT avec un objet JSON valide, sans texte autour.\n",
            )
            prompt, segs = assemble_prompt([*segs, retry_seg])

    return None, last_text, call_idx, trace_ids, usage_total


def build_agent_graph(
    llm: CachedLLMClient,
    embedder: FakeEmbedder | FastembedEmbedder,
    db_path: Path,
    pages_by_num: dict[int, str],
    traces_dir: Path,
    k: int = AGENT_K,
    max_tours: int = MAX_TOURS,
    vector_cache: dict[str, list[float]] | None = None,
    politique: str = "aucune",
) -> Any:
    """Construit et compile le graphe LangGraph de l'agent à 4 étapes.

    Entrée : llm (CachedLLMClient) ; embedder (FakeEmbedder | FastembedEmbedder) ;
    db_path (Path vers l'index sqlite-vec) ; pages_by_num (dict page -> texte) ;
    traces_dir (Path) ; k (int, défaut AGENT_K) ; max_tours (int, défaut MAX_TOURS) ;
    vector_cache (dict optionnel partagé pour les vecteurs de requêtes) ;
    politique (str dans POLITIQUES_CONTEXTE, défaut 'aucune').
    Comment : définit les 5 nœuds (planifier, recuperer, evaluer, outil, repondre) et
    leurs arêtes conditionnelles bornées par max_tours. Avec 'evaluer-m5', saute evaluer
    si tours >= max_tours après recuperer (R1) et applique filtre_pertinence au 1er
    appel evaluer (tours == 0, R2) sans modifier state['chunks']. Avec 'fusion', applique
    R1 et fusionne réponse et sources dans evaluer si le contexte suffit (sortie directe
    vers END ; en cas de repli vers repondre si la réponse manque ou si le JSON est illisible,
    consigne repli_fusion=True dans la dernière trace sans modifier history). Avec 'fusion-2',
    applique R1, garde le 1er evaluer (tours == 0) identique à 'aucune' et n'active la fusion
    qu'à partir du 2e appel evaluer (tours >= 1).
    Sortie : graphe LangGraph compilé prêt pour invoke().
    Piège : lève ValueError si politique est hors de POLITIQUES_CONTEXTE.
    """
    if politique not in POLITIQUES_CONTEXTE:
        raise ValueError(
            f"Politique de contexte inconnue : {politique!r} (attendue dans {POLITIQUES_CONTEXTE})."
        )

    def _marquer_derniere_trace(trace_ids: list[str], cle: str, valeur: Any) -> None:
        """Consigne un champ dans la dernière trace JSON enregistrée.

        Entrée : trace_ids (list[str]) ; cle (str, nom du champ) ; valeur (Any, sérialisable JSON).
        Comment : si trace_ids est non vide, lit traces_dir/<dernier_id>.json, ajoute cle=valeur
        et réécrit le fichier JSON ; ne fait rien si trace_ids est vide.
        Sortie : None.
        """
        if not trace_ids:
            return
        last_path = traces_dir / f"{trace_ids[-1]}.json"
        tr_data = json.loads(last_path.read_text(encoding="utf-8"))
        tr_data[cle] = valeur
        last_path.write_text(
            json.dumps(tr_data, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def _valider_sources(
        state: AgentState, raw_sources: Any, trace_ids: list[str]
    ) -> list[str]:
        """Filtre les sources citées contre le contexte et consigne les invalides.

        Entrée : state (AgentState) ; raw_sources (Any, liste brute extraite du JSON) ;
        trace_ids (list[str]) des appels déjà enregistrés.
        Comment : vérifie chaque source contre les id de chunks et page:<n> de outils,
        puis écrit sources_invalides dans la dernière trace si des sources manquent.
        Sortie : list[str] des sources valides conservées dans l'ordre d'origine.
        """
        valid_sources = {str(c["id"]) for c in state["chunks"]} | {
            f"page:{o['page']}" for o in state["outils"]
        }
        source_list = raw_sources if isinstance(raw_sources, list) else []
        kept: list[str] = []
        invalides: list[str] = []
        for src in source_list:
            s = str(src)
            if s in valid_sources:
                kept.append(s)
            else:
                invalides.append(s)

        if invalides:
            _marquer_derniere_trace(trace_ids, "sources_invalides", invalides)
        return kept

    def planifier(state: AgentState) -> dict[str, Any]:
        segs = [
            make_segment(
                "sys-plan",
                "system",
                "prompt_planifier",
                (
                    "Tu dois formuler une requête de recherche concise sur les Lois du Jeu IFAB. "
                    'Réponds en JSON : {"requete": "..."}.\n\n'
                ),
            ),
            make_segment("q-1", "question", state["qid"], f"Question : {state['question']}\n"),
        ]
        parsed, _, call_idx, trace_ids, usage_total = _call_json_with_retry(
            llm, traces_dir, state, "planifier", segs
        )
        requete = (
            str(parsed.get("requete", "")).strip() if parsed else ""
        ) or state["question"]
        return {
            "requete": requete,
            "history": [*state["history"], f"planifier: {requete}"],
            "call_index": call_idx,
            "trace_ids": trace_ids,
            "usage_total": usage_total,
        }

    def recuperer(state: AgentState) -> dict[str, Any]:
        """Récupère k chunks proches de la requête et injecte le distracteur au 1er passage.

        Entrée : state (AgentState), état courant contenant requete, chunks et distractor.
        Comment : vectorise requete, interroge sqlite-vec pour k chunks, fusionne sans
        doublon par id ; au premier passage uniquement, si distractor est fourni et absent
        des résultats, l'ajoute en fin de liste, sinon marque distracteur_deja_recupere.
        Sortie : dict partiel de mise à jour (chunks, et drapeaux si distractor présent).
        Piège : si distractor est None, renvoie uniquement {"chunks": merged} pour ne rien
        changer aux cas sans distracteur.
        """
        vecs, _ = embed_in_batches(
            [state["requete"]],
            embedder,
            cache=vector_cache,
            prefix=getattr(embedder, "query_prefix", ""),
            embed_fn=embedder.embed_queries,
        )
        found = search(db_path, vecs[0], k=k)
        seen_ids = {c["id"] for c in state["chunks"]}
        merged = list(state["chunks"])
        for c in found:
            if c["id"] not in seen_ids:
                seen_ids.add(c["id"])
                merged.append(c)

        distractor = state["distractor"]
        if distractor is not None and not state["distracteur_traite"]:
            if distractor["id"] in seen_ids:
                return {
                    "chunks": merged,
                    "distracteur_traite": True,
                    "distracteur_deja_recupere": True,
                }
            merged.append(distractor)
            return {
                "chunks": merged,
                "distracteur_traite": True,
            }
        return {"chunks": merged}

    def evaluer(state: AgentState) -> dict[str, Any]:
        eval_state = state
        if politique == "evaluer-m5" and state["tours"] == 0 and state["chunks"]:
            scores = scores_question(state["question"], state["chunks"], embedder, vector_cache)
            distractor_id = (
                str(state["distractor"]["id"]) if state["distractor"] is not None else None
            )
            chunk_ids = [str(c["id"]) for c in state["chunks"]]
            kept_ids = set(
                filtre_pertinence(chunk_ids, scores, distractor_id, SEUIL_PERT_EVALUER)
            )
            kept_chunks = [c for c in state["chunks"] if str(c["id"]) in kept_ids]
            eval_state = {**state, "chunks": kept_chunks}

        fusionne = politique == "fusion" or (politique == "fusion-2" and state["tours"] >= 1)
        if fusionne:
            sys_seg = make_segment(
                "sys-eval-fusion",
                "system",
                "prompt_evaluer_fusion",
                (
                    "Tu dois évaluer si le contexte suffit pour répondre à la question. "
                    "S'il suffit, réponds à la question en t'appuyant uniquement sur le contexte fourni. "
                    'Réponds en JSON : {"assez": true, "reponse": "...", "sources": ["id_chunk", ...]} '
                    'si le contexte suffit, sinon {"assez": false, "action": "lire_page"|"chercher", '
                    '"requete": string|null, "page": int|null}.\n\n'
                ),
            )
        else:
            sys_seg = make_segment(
                "sys-eval",
                "system",
                "prompt_evaluer",
                (
                    "Tu dois évaluer si le contexte suffit pour répondre à la question. "
                    'Réponds en JSON : {"assez": true|false, "action": "lire_page"|"chercher"|null, '
                    '"requete": string|null, "page": int|null}.\n\n'
                ),
            )

        segs = [
            sys_seg,
            make_segment("q-1", "question", state["qid"], f"Question : {state['question']}\n\n"),
            *_context_segments(eval_state),
        ]
        parsed, _, call_idx, trace_ids, usage_total = _call_json_with_retry(
            llm, traces_dir, state, "evaluer", segs
        )

        if fusionne:
            if parsed is not None:
                assez_val = bool(parsed.get("assez", True))
                if not assez_val:
                    req_val = parsed.get("requete")
                    requete = (
                        str(req_val).strip()
                        if isinstance(req_val, str) and req_val.strip()
                        else state["requete"]
                    )
                    raw_page = parsed.get("page")
                    return {
                        "assez": False,
                        "repondu": False,
                        "action": parsed.get("action"),
                        "requete": requete,
                        "tool_page": int(raw_page) if isinstance(raw_page, int) else None,
                        "call_index": call_idx,
                        "trace_ids": trace_ids,
                        "usage_total": usage_total,
                    }
                raw_rep = parsed.get("reponse")
                if isinstance(raw_rep, str) and raw_rep.strip():
                    kept = _valider_sources(state, parsed.get("sources"), trace_ids)
                    return {
                        "assez": True,
                        "repondu": True,
                        "reponse": raw_rep.strip(),
                        "sources": kept,
                        "action": None,
                        "requete": state["requete"],
                        "tool_page": None,
                        "call_index": call_idx,
                        "trace_ids": trace_ids,
                        "usage_total": usage_total,
                    }
            _marquer_derniere_trace(trace_ids, "repli_fusion", True)
            return {
                "assez": True,
                "repondu": False,
                "action": None,
                "requete": state["requete"],
                "tool_page": None,
                "call_index": call_idx,
                "trace_ids": trace_ids,
                "usage_total": usage_total,
            }

        if parsed is None:
            assez = True
            action = None
            requete = state["requete"]
            tool_page = None
        else:
            assez = bool(parsed.get("assez", True))
            action = parsed.get("action")
            req_val = parsed.get("requete")
            requete = str(req_val).strip() if isinstance(req_val, str) and req_val.strip() else state["requete"]
            raw_page = parsed.get("page")
            tool_page = int(raw_page) if isinstance(raw_page, int) else None

        return {
            "assez": assez,
            "action": action,
            "requete": requete,
            "tool_page": tool_page,
            "call_index": call_idx,
            "trace_ids": trace_ids,
            "usage_total": usage_total,
        }

    def outil(state: AgentState) -> dict[str, Any]:
        tours = state["tours"] + 1
        outils = list(state["outils"])
        history = list(state["history"])
        action = state["action"]
        page = state["tool_page"]

        if action == "lire_page" and page is not None and page in pages_by_num:
            if not any(o["page"] == page for o in outils):
                outils.append({"page": page, "text": pages_by_num[page]})
            history.append(f"outil: lire_page({page})")
        elif action == "chercher":
            history.append(f"outil: chercher({state['requete']})")
        else:
            history.append(f"outil: {action}")

        return {"tours": tours, "outils": outils, "history": history}

    def repondre(state: AgentState) -> dict[str, Any]:
        segs = [
            make_segment(
                "sys-rep",
                "system",
                "prompt_repondre",
                (
                    "Réponds à la question en t'appuyant uniquement sur le contexte fourni. "
                    'Réponds en JSON : {"reponse": "...", "sources": ["id_chunk", ...]}.\n\n'
                ),
            ),
            make_segment("q-1", "question", state["qid"], f"Question : {state['question']}\n\n"),
            *_context_segments(state),
        ]
        parsed, raw_text, call_idx, trace_ids, usage_total = _call_json_with_retry(
            llm, traces_dir, state, "repondre", segs
        )

        if parsed is None:
            return {
                "reponse": raw_text,
                "sources": [],
                "call_index": call_idx,
                "trace_ids": trace_ids,
                "usage_total": usage_total,
            }

        reponse_txt = str(parsed.get("reponse", "")).strip() or raw_text
        kept = _valider_sources(state, parsed.get("sources"), trace_ids)

        return {
            "reponse": reponse_txt,
            "sources": kept,
            "call_index": call_idx,
            "trace_ids": trace_ids,
            "usage_total": usage_total,
        }

    def route_after_recuperer(state: AgentState) -> str:
        if state["tours"] >= max_tours:
            return "repondre"
        return "evaluer"

    def route_after_evaluer(state: AgentState) -> str:
        if state["repondu"]:
            return END
        if state["assez"] or state["tours"] >= max_tours:
            return "repondre"
        return "outil"

    builder = StateGraph(AgentState)
    builder.add_node("planifier", planifier)
    builder.add_node("recuperer", recuperer)
    builder.add_node("evaluer", evaluer)
    builder.add_node("outil", outil)
    builder.add_node("repondre", repondre)

    builder.add_edge(START, "planifier")
    builder.add_edge("planifier", "recuperer")
    if politique in ("evaluer-m5", "fusion", "fusion-2"):
        builder.add_conditional_edges(
            "recuperer",
            route_after_recuperer,
            {"evaluer": "evaluer", "repondre": "repondre"},
        )
    else:
        builder.add_edge("recuperer", "evaluer")
    builder.add_conditional_edges(
        "evaluer",
        route_after_evaluer,
        {"repondre": "repondre", "outil": "outil", END: END},
    )
    builder.add_edge("outil", "recuperer")
    builder.add_edge("repondre", END)
    return builder.compile()


def run_question(
    graph: Any,
    qid: str,
    question: str,
    distractor: dict[str, Any] | None = None,
) -> AgentState:
    """Exécute le graphe compilé sur une question et renvoie l'état final.

    Entrée : graph (compilé par build_agent_graph) ; qid (str) ; question (str) ;
    distractor (dict optionnel représentant le chunk distracteur fixed-1600, ou None).
    Comment : initialise AgentState avec des listes vides, tours=0, repondu=False et les
    drapeaux distracteur_traite/distracteur_deja_recupere à False, puis appelle graph.invoke.
    Sortie : AgentState final contenant reponse, sources, chunks, trace_ids, usage_total
    et l'état du distracteur.
    """
    initial: AgentState = {
        "qid": qid,
        "question": question,
        "requete": question,
        "chunks": [],
        "outils": [],
        "action": None,
        "tool_page": None,
        "assez": False,
        "repondu": False,
        "tours": 0,
        "reponse": "",
        "sources": [],
        "history": [],
        "call_index": 0,
        "trace_ids": [],
        "usage_total": {"prompt_tokens": 0, "output_tokens": 0, "total": 0},
        "distractor": distractor,
        "distracteur_traite": False,
        "distracteur_deja_recupere": False,
    }
    return graph.invoke(initial)
