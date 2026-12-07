"""Sonde des scores de similarité entre requêtes de l'agent et chunks M3/M4 (M5b1).

Usage :
  python -m lab.relevance_probe --out results/relevance/scores.json [--fake]
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from agent.config import AGENT_K
from lab.ablation import (
    DEFAULT_CONTEXTS_PATH,
    DEFAULT_IMPORTANCE_PATH,
    DEFAULT_QUESTIONS_M3_PATH,
)
from rag.chunking import make_chunks
from rag.config import (
    DEFAULT_PAGES_PATH,
    EMBEDDING_DOC_PREFIX,
    EMBEDDING_MAX_TOKENS,
    EMBEDDING_MODEL,
    EMBEDDING_QUERY_PREFIX,
)
from rag.corpus import load_pages
from rag.embeddings import FakeEmbedder, FastembedEmbedder, embed_in_batches

DEFAULT_OUT_PATH = Path("results/relevance/scores.json")
_HISTORY_HEADER = "Historique des recherches :"
_PLANIFIER_PREFIX = "planifier: "
_CHERCHER_PREFIX = "outil: chercher("


def parse_history_queries(text: str) -> list[str]:
    """Extrait la liste ordonnée des requêtes de recherche depuis un segment history.

    Entrée : text (str), texte brut du segment de type 'history' d'un contexte M3.
    Comment : vérifie la ligne d'en-tête « Historique des recherches : », puis parse
    chaque ligne non vide au format « planifier: <requête> » ou « outil: chercher(<requête>) ».
    Exemple : « Historique des recherches :\\nplanifier: hors-jeu\\n » -> ["hors-jeu"].
    Sortie : list[str] des requêtes non vides dans l'ordre d'exécution.
    Piège : lève ValueError si l'en-tête manque, si aucune requête n'est présente ou sur
    toute ligne non reconnue (ex. « outil: lire_page(3) »).
    """
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines or lines[0] != _HISTORY_HEADER:
        raise ValueError(f"En-tête d'historique invalide : {lines[:1]!r}.")
    if len(lines) < 2:
        raise ValueError("Aucune requête trouvée dans l'historique.")

    queries: list[str] = []
    for line in lines[1:]:
        if line.startswith(_PLANIFIER_PREFIX):
            query = line[len(_PLANIFIER_PREFIX) :].strip()
        elif line.startswith(_CHERCHER_PREFIX) and line.endswith(")"):
            query = line[len(_CHERCHER_PREFIX) : -1].strip()
        else:
            raise ValueError(f"Ligne d'historique non reconnue : {line!r}.")
        if not query:
            raise ValueError(f"Requête vide dans la ligne d'historique : {line!r}.")
        queries.append(query)
    return queries


def _cosine_sim(vec_a: Sequence[float], vec_b: Sequence[float]) -> float:
    """Calcule la similarité cosinus bornée dans [-1, 1] entre deux vecteurs."""
    if not vec_a or len(vec_a) != len(vec_b):
        raise ValueError("Les vecteurs doivent être non vides et de même dimension.")
    dot = sum(float(a) * float(b) for a, b in zip(vec_a, vec_b, strict=True))
    norm_a = math.sqrt(sum(float(a) * float(a) for a in vec_a))
    norm_b = math.sqrt(sum(float(b) * float(b) for b in vec_b))
    if norm_a == 0.0 or norm_b == 0.0:
        raise ValueError("Vecteur nul impossible à comparer par cosinus.")
    score = dot / (norm_a * norm_b)
    return max(-1.0, min(1.0, score))


def simulate_context_order(
    query_vecs: Sequence[Sequence[float]],
    chunk_vecs_by_id: dict[str, Sequence[float]],
    distractor_id: str | None,
    k: int = AGENT_K,
) -> list[str]:
    """Simule l'ordre exact des chunk_id récupérés par les nœuds recuperer de l'agent.

    Entrée : query_vecs (Sequence[Sequence[float]]) des vecteurs requêtes dans l'ordre
    historique ; chunk_vecs_by_id (dict[str, Sequence[float]]) de tous les chunks indexés ;
    distractor_id (str | None), identifiant du distracteur planté éventuel ; k (int > 0,
    défaut AGENT_K = 5).
    Comment : pour chaque requête, trie les chunks par similarité cosinus décroissante,
    prend le top-k et ajoute les identifiants encore absents. Après la 1re requête
    uniquement, ajoute distractor_id en fin de liste s'il n'a pas déjà été récupéré.
    Sortie : list[str] des chunk_id dans l'ordre du prompt repondre.
    Piège : lève ValueError si k <= 0, query_vecs ou chunk_vecs_by_id est vide, ou si
    distractor_id est fourni mais absent de chunk_vecs_by_id.
    """
    if k <= 0:
        raise ValueError("k doit être strictement positif.")
    if not query_vecs:
        raise ValueError("query_vecs ne doit pas être vide.")
    if not chunk_vecs_by_id:
        raise ValueError("chunk_vecs_by_id ne doit pas être vide.")
    if distractor_id is not None and distractor_id not in chunk_vecs_by_id:
        raise ValueError(f"Distracteur {distractor_id!r} absent de chunk_vecs_by_id.")

    merged: list[str] = []
    seen: set[str] = set()
    chunk_items = list(chunk_vecs_by_id.items())

    for idx, q_vec in enumerate(query_vecs):
        ranked = sorted(
            chunk_items,
            key=lambda item: _cosine_sim(q_vec, item[1]),
            reverse=True,
        )[:k]
        for cid, _ in ranked:
            if cid not in seen:
                seen.add(cid)
                merged.append(cid)
        if idx == 0 and distractor_id is not None and distractor_id not in seen:
            seen.add(distractor_id)
            merged.append(distractor_id)

    return merged


def compute_relevance_scores(
    contexts: dict[str, Any],
    questions: list[dict[str, Any]],
    importance: dict[str, Any],
    chunks_by_id: dict[str, dict[str, Any]],
    embedder: FakeEmbedder | FastembedEmbedder,
) -> dict[str, Any]:
    """Calcule les scores de pertinence question/requêtes pour les 30 contextes figés M3.

    Entrée : contexts (dict issu de m3-repondre-contexts.json) ; questions (list[dict] M3) ;
    importance (dict issu de m4-chunk-importance.json) ; chunks_by_id (dict[str, dict] des
    chunks de la variante figée) ; embedder (FakeEmbedder | FastembedEmbedder).
    Comment : vectorise tous les chunks via doc_prefix/embed_documents et toutes les
    questions + requêtes extraites via query_prefix/embed_queries (même chemin que l'agent),
    simule l'ordre top-AGENT_K + distracteur pour vérifier la reproduction de l'ordre figé,
    puis calcule score_question, scores_requetes et score_max_requetes pour chaque chunk.
    Sortie : dict contenant modele, nb_reproduits et questions[qid] (requetes, reproduction,
    ordre_simule, chunks).
    Piège : lève ValueError si un qid manque, si le segment history est invalide ou si les
    chunk_id entre contexts et importance divergent.
    """
    ctx_questions = contexts["questions"]
    imp_questions = importance["questions"]
    chunk_ids = list(chunks_by_id.keys())
    if not chunk_ids:
        raise ValueError("chunks_by_id ne doit pas être vide.")

    doc_prefix = getattr(embedder, "doc_prefix", "")
    query_prefix = getattr(embedder, "query_prefix", "")

    chunk_vecs, _ = embed_in_batches(
        [str(chunks_by_id[cid]["embed_text"]) for cid in chunk_ids],
        embedder,
        prefix=doc_prefix,
        embed_fn=embedder.embed_documents,
    )
    chunk_vecs_by_id: dict[str, list[float]] = dict(zip(chunk_ids, chunk_vecs, strict=True))

    parsed_by_qid: dict[str, dict[str, Any]] = {}
    texts_to_embed: list[str] = []

    for q in questions:
        qid = str(q["id"])
        if qid not in ctx_questions:
            raise ValueError(f"Contexte figé absent pour {qid}.")
        if qid not in imp_questions:
            raise ValueError(f"Importance M4 absente pour {qid}.")

        segs = ctx_questions[qid]["segments"]
        history_segs = [seg for seg in segs if seg["type"] == "history"]
        if len(history_segs) != 1:
            raise ValueError(
                f"Attendu exactement 1 segment history pour {qid}, trouvé {len(history_segs)}."
            )
        requetes = parse_history_queries(str(history_segs[0]["text"]))

        frozen_chunk_ids = [str(seg["source"]) for seg in segs if seg["type"] == "chunk"]
        imp_chunks = imp_questions[qid]["chunks"]
        imp_chunk_ids = [str(c["chunk_id"]) for c in imp_chunks]
        if frozen_chunk_ids != imp_chunk_ids:
            raise ValueError(f"Divergence de chunk_id pour {qid} entre contexte et importance M4.")
        for cid in frozen_chunk_ids:
            if cid not in chunk_vecs_by_id:
                raise ValueError(f"Chunk {cid!r} de {qid} absent de chunks_by_id.")

        distractors = [str(c["chunk_id"]) for c in imp_chunks if bool(c["distracteur"])]
        if len(distractors) > 1:
            raise ValueError(f"Plusieurs distracteurs déclarés pour {qid} : {distractors}.")
        distractor_id = distractors[0] if distractors else None

        q_text = str(q["question"])
        texts_to_embed.append(q_text)
        texts_to_embed.extend(requetes)
        parsed_by_qid[qid] = {
            "question": q_text,
            "requetes": requetes,
            "frozen_chunk_ids": frozen_chunk_ids,
            "imp_chunks": imp_chunks,
            "distractor_id": distractor_id,
        }

    all_query_vecs, _ = embed_in_batches(
        texts_to_embed,
        embedder,
        prefix=query_prefix,
        embed_fn=embedder.embed_queries,
    )
    vec_by_query_text = dict(zip(texts_to_embed, all_query_vecs, strict=True))

    questions_out: dict[str, dict[str, Any]] = {}
    nb_reproduits = 0

    for q in questions:
        qid = str(q["id"])
        meta = parsed_by_qid[qid]
        q_vec = vec_by_query_text[meta["question"]]
        req_vecs = [vec_by_query_text[r] for r in meta["requetes"]]

        ordre_simule = simulate_context_order(
            query_vecs=req_vecs,
            chunk_vecs_by_id=chunk_vecs_by_id,
            distractor_id=meta["distractor_id"],
            k=AGENT_K,
        )
        reproduction = ordre_simule == meta["frozen_chunk_ids"]
        if reproduction:
            nb_reproduits += 1

        chunks_out: list[dict[str, Any]] = []
        for rang, imp_c in enumerate(meta["imp_chunks"]):
            cid = str(imp_c["chunk_id"])
            c_vec = chunk_vecs_by_id[cid]
            score_question = _cosine_sim(q_vec, c_vec)
            scores_requetes = [_cosine_sim(r_vec, c_vec) for r_vec in req_vecs]
            chunks_out.append(
                {
                    "chunk_id": cid,
                    "rang": rang,
                    "distracteur": bool(imp_c["distracteur"]),
                    "statut": str(imp_c["statut"]),
                    "delta": int(imp_c["delta"]),
                    "tokens": int(imp_c["tokens"]),
                    "score_question": score_question,
                    "scores_requetes": scores_requetes,
                    "score_max_requetes": max(scores_requetes),
                }
            )

        questions_out[qid] = {
            "requetes": list(meta["requetes"]),
            "reproduction": reproduction,
            "ordre_simule": ordre_simule,
            "chunks": chunks_out,
        }

    return {
        "modele": str(getattr(embedder, "model_name", EMBEDDING_MODEL)),
        "nb_reproduits": nb_reproduits,
        "questions": questions_out,
    }


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    """Analyse les arguments CLI de lab.relevance_probe."""
    parser = argparse.ArgumentParser(
        description="Calcule les scores de similarité embeddings des contextes figés M3."
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT_PATH)
    parser.add_argument("--contexts", type=Path, default=DEFAULT_CONTEXTS_PATH)
    parser.add_argument("--questions", type=Path, default=DEFAULT_QUESTIONS_M3_PATH)
    parser.add_argument("--importance", type=Path, default=DEFAULT_IMPORTANCE_PATH)
    parser.add_argument("--pages", type=Path, default=DEFAULT_PAGES_PATH)
    parser.add_argument(
        "--fake",
        action="store_true",
        help="Utilise FakeEmbedder au lieu de FastembedEmbedder (pour tests locaux).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Point d'entrée CLI de lab.relevance_probe.

    Entrée : argv (list[str] | None, défaut sys.argv).
    Comment : charge les contextes M3, questions, importance M4 et chunks ; instancie
    FakeEmbedder (--fake) ou FastembedEmbedder ; calcule et écrit les scores dans --out.
    Sortie : code 0 si écrit (--fake toujours 0 ; sans --fake, code 1 si nb_reproduits < nb_questions).
    Piège : écrit toujours le fichier --out avant de retourner 1 en cas de reproduction partielle.
    """
    args = _parse_args(argv)
    contexts = json.loads(Path(args.contexts).read_text(encoding="utf-8"))
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))
    importance = json.loads(Path(args.importance).read_text(encoding="utf-8"))
    pages = load_pages(Path(args.pages))
    chunks_by_id = {c["id"]: c for c in make_chunks(pages, str(contexts["variant"]))}

    embedder: FakeEmbedder | FastembedEmbedder
    if args.fake:
        embedder = FakeEmbedder()
    else:
        embedder = FastembedEmbedder(
            model_name=EMBEDDING_MODEL,
            max_tokens=EMBEDDING_MAX_TOKENS,
            query_prefix=EMBEDDING_QUERY_PREFIX,
            doc_prefix=EMBEDDING_DOC_PREFIX,
        )

    result = compute_relevance_scores(contexts, questions, importance, chunks_by_id, embedder)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        f"Scores pertinence écrits : {out_path} | modele={result['modele']} "
        f"| reproduits={result['nb_reproduits']}/{len(questions)}"
    )
    if not args.fake and result["nb_reproduits"] < len(questions):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
