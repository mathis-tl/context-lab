"""Recherche lexicale TF-IDF en Python pur et mélange à poids fixe par z-scores."""

from __future__ import annotations

import math
import re
from collections import Counter
from collections.abc import Sequence

_WORD_RE = re.compile(r"[a-zàâçéèêëîïôûùü]+")


def _tokenize_lexical(text: str) -> list[str]:
    """Extrait les mots alphabétiques français en minuscules de longueur > 2."""
    return [w for w in _WORD_RE.findall(text.lower()) if len(w) > 2]


def _tfidf_vector(
    counts: Counter[str],
    idf: dict[str, float],
) -> tuple[dict[str, float], float]:
    """Calcule le vecteur TF-IDF creux et sa norme L2 à partir des fréquences."""
    vec: dict[str, float] = {}
    sq_sum = 0.0
    for term, n in counts.items():
        w_idf = idf.get(term)
        if w_idf is None:
            continue
        w = (1.0 + math.log(n)) * w_idf
        vec[term] = w
        sq_sum += w * w
    return vec, math.sqrt(sq_sum)


def tfidf_scores(
    question_texts: Sequence[str],
    chunk_texts: Sequence[str],
) -> list[list[float]]:
    """Calcule la similarité cosinus TF-IDF entre chaque question et chaque chunk.

    Entrée : question_texts (Sequence[str]) ; chunk_texts (Sequence[str]).
    Comment : découpe en mots minuscules ([a-zàâçéèêëîïôûùü]+, longueur > 2), calcule
    idf(t) = ln(N / df(t)) sur les chunks, pondère chaque terme par (1 + ln(n)) * idf(t),
    ignore les mots absents du corpus, puis calcule le cosinus question × chunk.
    Sortie : list[list[float]] de dimension len(question_texts) × len(chunk_texts).
    """
    n_docs = len(chunk_texts)
    if not question_texts or n_docs == 0:
        return [[0.0] * n_docs for _ in question_texts]

    doc_counts = [Counter(_tokenize_lexical(txt)) for txt in chunk_texts]
    df: Counter[str] = Counter()
    for counts in doc_counts:
        df.update(counts.keys())

    idf = {term: math.log(n_docs / freq) for term, freq in df.items() if freq > 0}
    doc_vecs = [_tfidf_vector(counts, idf) for counts in doc_counts]

    scores: list[list[float]] = []
    for q_text in question_texts:
        q_vec, q_norm = _tfidf_vector(Counter(_tokenize_lexical(q_text)), idf)
        if q_norm == 0.0:
            scores.append([0.0] * n_docs)
            continue
        row: list[float] = []
        for d_vec, d_norm in doc_vecs:
            if d_norm == 0.0:
                row.append(0.0)
                continue
            dot = sum(w * d_vec[t] for t, w in q_vec.items() if t in d_vec)
            row.append(dot / (q_norm * d_norm))
        scores.append(row)
    return scores


def _z_scores(values: Sequence[float]) -> list[float]:
    """Centre et réduit une séquence par son écart-type de population (1.0 si nul)."""
    n = len(values)
    if n == 0:
        return []
    mean = sum(values) / n
    var = sum((x - mean) ** 2 for x in values) / n
    std = math.sqrt(var)
    denom = std if std > 0.0 else 1.0
    return [(x - mean) / denom for x in values]


def mix_scores(
    model_scores: Sequence[Sequence[float]],
    lex_scores: Sequence[Sequence[float]],
    alpha: float = 0.5,
) -> list[list[float]]:
    """Mélange les scores modèle et lexicaux par z-score question par question.

    Entrée : model_scores et lex_scores (matrices question × chunk de mêmes dimensions) ;
    alpha (float, défaut 0.5, poids du modèle).
    Comment : pour chaque question, applique z(a) = (a - moyenne) / écart_type_population
    (écart nul remplacé par 1), puis calcule alpha * z(modèle) + (1 - alpha) * z(mots).
    Sortie : list[list[float]] de même forme que model_scores.
    Piège : lève ValueError si les dimensions de model_scores et lex_scores diffèrent.
    """
    if len(model_scores) != len(lex_scores):
        raise ValueError("model_scores et lex_scores doivent avoir le même nombre de questions.")
    resultat: list[list[float]] = []
    for m_row, l_row in zip(model_scores, lex_scores, strict=True):
        if len(m_row) != len(l_row):
            raise ValueError("Chaque ligne de model_scores et lex_scores doit avoir la même taille.")
        zm = _z_scores(m_row)
        zl = _z_scores(l_row)
        resultat.append([alpha * a + (1.0 - alpha) * b for a, b in zip(zm, zl, strict=True)])
    return resultat
