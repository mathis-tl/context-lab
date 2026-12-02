"""Découpage du corpus en chunks selon quatre variantes (fixed-400/800/1600 et structure)."""

from __future__ import annotations

import re
from bisect import bisect_right
from statistics import median

from rag.config import (
    DEFAULT_PAGES_PATH,
    FIXED_OVERLAP,
    FIXED_SIZES,
    STRUCTURE_MAX_CHARS,
    STRUCTURE_MIN_CHARS,
    STRUCTURE_SPLIT_LEVEL,
    VARIANTS,
)
from rag.corpus import load_pages
from rag.textnorm import drop_struck_text, strip_strike_marks

_STRUCK_RE = re.compile(r"~~(.*?)~~", flags=re.DOTALL)


def _struck_spans(texte: str) -> list[tuple[int, int]]:
    return [(m.start(), m.end()) for m in _STRUCK_RE.finditer(texte)]


def _containing_span(pos: int, spans: list[tuple[int, int]]) -> tuple[int, int] | None:
    for debut, fin in spans:
        if debut < pos < fin:
            return (debut, fin)
        if debut >= pos:
            break
    return None


def _count_struck_chars(texte: str) -> int:
    return sum(len(m.group(1)) for m in _STRUCK_RE.finditer(texte))


def _build_chunk(
    chunk_id: str,
    variant: str,
    text: str,
    page_start: int,
    page_end: int,
    section: str,
) -> dict:
    embed_text = drop_struck_text(text)
    if not embed_text.strip():
        raise ValueError(f"Le chunk {chunk_id} a un embed_text vide après retrait des passages barrés.")
    return {
        "id": chunk_id,
        "variant": variant,
        "text": text,
        "embed_text": embed_text,
        "page_start": page_start,
        "page_end": page_end,
        "section": section,
        "n_chars": len(text),
        "n_struck_chars": _count_struck_chars(text),
    }


def make_streams(pages: list[dict]) -> list[list[dict]]:
    """Regroupe les pages de numéros consécutifs en flux continus de lecture.

    Entrée : pages (list[dict]), chaque élément ayant la clé « page » (int) et « lines ».
    Comment : parcourt les pages dans l'ordre ; ouvre un nouveau flux dès que le numéro
    de page courant n'est pas égal au précédent + 1. Exemple : pages 117..161 puis
    179..201 donnent deux flux distincts qu'aucun chunk ne doit chevaucher.
    Sortie : list[list[dict]] des flux non vides ; liste vide si pages est vide.
    Piège : suppose que pages est déjà trié par numéro de page croissant.
    """
    if not pages:
        return []
    streams: list[list[dict]] = [[pages[0]]]
    for page in pages[1:]:
        if page["page"] == streams[-1][-1]["page"] + 1:
            streams[-1].append(page)
        else:
            streams.append([page])
    return streams


def _stream_text_and_index(stream: list[dict]) -> tuple[str, list[int], list[int], list[str]]:
    """Concatène les lignes d'un flux avec des index de page et de section par ligne."""
    lignes_texte: list[str] = []
    offsets: list[int] = []
    line_pages: list[int] = []
    line_sections: list[str] = []
    section_courante = ""
    pos = 0
    for page in stream:
        num_page = page["page"]
        for ligne in page["lines"]:
            texte = ligne["text"]
            if ligne["level"] >= 1:
                section_courante = strip_strike_marks(texte).strip()
            offsets.append(pos)
            line_pages.append(num_page)
            line_sections.append(section_courante)
            lignes_texte.append(texte)
            pos += len(texte) + 1  # +1 pour le '\n'
    return "\n".join(lignes_texte), offsets, line_pages, line_sections


def _find_fixed_end(texte: str, start: int, size: int, spans: list[tuple[int, int]]) -> int:
    """Calcule la borne de fin <= start + size sur une frontière de mot et hors « ~~…~~ »."""
    n = len(texte)
    if start + size >= n:
        return n
    limite = start + size
    if texte[limite].isspace():
        end = limite
    else:
        pos = limite - 1
        while pos > start and not texte[pos].isspace():
            pos -= 1
        end = pos if pos > start else limite
    span = _containing_span(end, spans)
    if span is not None and span[0] > start:
        end = span[0]
    while end > start and texte[end - 1].isspace():
        end -= 1
    if end <= start:
        # Mot ou passage barré plus long que la fenêtre : avancer jusqu'à sa fin.
        span = _containing_span(start + 1, spans)
        if span is not None:
            return span[1]
        pos = start
        while pos < n and not texte[pos].isspace():
            pos += 1
        return pos
    return end


def _find_next_start(
    texte: str,
    prev_start: int,
    end: int,
    overlap: int,
    spans: list[tuple[int, int]],
) -> int:
    """Calcule le début du chunk suivant au début du mot contenant end - overlap."""
    target = max(0, end - overlap)
    # Si target tombe sur un espace, reculer dans le mot précédent pour garder overlap >= cible.
    pos = target
    if pos < len(texte) and texte[pos].isspace():
        while pos > 0 and texte[pos - 1].isspace():
            pos -= 1
    while pos > 0 and not texte[pos - 1].isspace():
        pos -= 1
    span = _containing_span(pos, spans)
    if span is not None:
        pos = span[0]
        while pos > 0 and not texte[pos - 1].isspace():
            pos -= 1
    if pos <= prev_start:
        pos = end
        while pos < len(texte) and texte[pos].isspace():
            pos += 1
    return pos


def chunk_fixed(
    streams: list[list[dict]],
    size: int,
    overlap: int = FIXED_OVERLAP,
    variant: str | None = None,
) -> list[dict]:
    """Découpe chaque flux en fenêtres de taille fixe sans couper les mots ni les « ~~…~~ ».

    Entrée : streams (list[list[dict]]) issus de make_streams ; size (int > 0, caractères) ;
    overlap (int >= 0, défaut FIXED_OVERLAP = 120) ; variant (str optionnel, défaut « fixed-{size} »).
    Comment : 1) joint les lignes d'un flux par « \\n » ; 2) place la fin à au plus size caractères
    en reculant au dernier blanc, puis au début du passage « ~~…~~ » s'il est coupé ; 3) recule
    le chunk suivant au début du mot contenant fin - overlap (ou du passage « ~~…~~ ») pour
    garantir un chevauchement >= overlap. Exemple : size=400, overlap=120 sur le flux 1.
    Sortie : list[dict] de chunks avec id, variant, text, embed_text, page_start, page_end,
    section, n_chars, n_struck_chars.
    Piège : lève ValueError si size <= 0, overlap < 0, overlap >= size, ou si un chunk produit
    un embed_text vide.
    """
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError(f"Paramètres invalides : size={size}, overlap={overlap}.")
    nom_variante = variant or f"fixed-{size}"
    chunks: list[dict] = []
    compteur = 1

    for stream in streams:
        texte, offsets, line_pages, line_sections = _stream_text_and_index(stream)
        if not texte:
            continue
        spans = _struck_spans(texte)
        start = 0
        while start < len(texte):
            while start < len(texte) and texte[start].isspace():
                start += 1
            if start >= len(texte):
                break
            end = _find_fixed_end(texte, start, size, spans)
            morceau = texte[start:end].strip()
            if morceau:
                idx_debut = bisect_right(offsets, start) - 1
                idx_fin = bisect_right(offsets, max(start, end - 1)) - 1
                chunks.append(
                    _build_chunk(
                        chunk_id=f"{nom_variante}-{compteur:04d}",
                        variant=nom_variante,
                        text=morceau,
                        page_start=line_pages[max(0, idx_debut)],
                        page_end=line_pages[max(0, idx_fin)],
                        section=line_sections[max(0, idx_debut)],
                    )
                )
                compteur += 1
            if end >= len(texte):
                break
            start = _find_next_start(texte, start, end, overlap, spans)

    return chunks


def _section_text(lignes: list[tuple[int, str, int]]) -> str:
    return "\n".join(t for _, t, _ in lignes)


def _split_lines_by_max(
    lignes: list[tuple[int, str, int]],
    max_chars: int,
) -> list[list[tuple[int, str, int]]]:
    """Découpe une liste de lignes aux frontières de lignes sans dépasser max_chars."""
    groupes: list[list[tuple[int, str, int]]] = []
    courant: list[tuple[int, str, int]] = []
    taille = 0
    for item in lignes:
        ajout = len(item[1]) + (1 if courant else 0)
        if courant and taille + ajout > max_chars:
            groupes.append(courant)
            courant = [item]
            taille = len(item[1])
        else:
            courant.append(item)
            taille += ajout
    if courant:
        groupes.append(courant)
    return groupes


def _split_long_section(
    lignes: list[tuple[int, str, int]],
    max_chars: int,
) -> list[list[tuple[int, str, int]]]:
    """Découpe une section > max_chars d'abord aux lignes de niveau 3 puis aux lignes."""
    sous_sections: list[list[tuple[int, str, int]]] = []
    courant: list[tuple[int, str, int]] = []
    for item in lignes:
        if item[2] == 3 and courant:
            sous_sections.append(courant)
            courant = [item]
        else:
            courant.append(item)
    if courant:
        sous_sections.append(courant)

    resultat: list[list[tuple[int, str, int]]] = []
    for sous in sous_sections:
        if len(_section_text(sous)) <= max_chars:
            resultat.append(sous)
        else:
            resultat.extend(_split_lines_by_max(sous, max_chars))
    return resultat


def chunk_structure(
    streams: list[list[dict]],
    split_level: int = STRUCTURE_SPLIT_LEVEL,
    max_chars: int = STRUCTURE_MAX_CHARS,
    min_chars: int = STRUCTURE_MIN_CHARS,
) -> list[dict]:
    """Découpe chaque flux selon les titres (niveaux 1–3) sans chevauchement.

    Entrée : streams (list[list[dict]]) issus de make_streams ; split_level (int, défaut 2) ;
    max_chars (int, défaut 1600) ; min_chars (int, défaut 150).
    Comment : 1) ouvre une section à chaque ligne de titre de niveau 1..split_level ; 2) fusionne
    toute section < min_chars avec la suivante du même flux (ou la précédente si c'est la
    dernière) ; 3) découpe toute section > max_chars d'abord aux lignes de niveau 3 puis aux
    frontières de lignes sans chevauchement. Aucun titre parent n'est recopié dans le texte.
    Sortie : list[dict] de chunks (variante « structure ») avec les mêmes métadonnées que
    chunk_fixed.
    Piège : lève ValueError si un chunk a un embed_text vide après retrait des passages barrés.
    """
    chunks: list[dict] = []
    compteur = 1

    for stream in streams:
        sections: list[tuple[str, list[tuple[int, str, int]]]] = []
        titre_courant = ""
        lignes_courantes: list[tuple[int, str, int]] = []

        for page in stream:
            num_page = page["page"]
            for ligne in page["lines"]:
                lvl = ligne["level"]
                txt = ligne["text"]
                if 1 <= lvl <= split_level:
                    if lignes_courantes:
                        sections.append((titre_courant, lignes_courantes))
                    titre_courant = strip_strike_marks(txt).strip()
                    lignes_courantes = [(num_page, txt, lvl)]
                else:
                    lignes_courantes.append((num_page, txt, lvl))
        if lignes_courantes:
            sections.append((titre_courant, lignes_courantes))

        # Fusion des sections trop courtes (< min_chars) dans le même flux.
        i = 0
        while i < len(sections) and len(sections) > 1:
            titre, lignes = sections[i]
            if len(_section_text(lignes)) < min_chars:
                if i + 1 < len(sections):
                    titre_suiv, lignes_suiv = sections[i + 1]
                    sections[i + 1] = (titre_suiv or titre, lignes + lignes_suiv)
                    sections.pop(i)
                    continue
                titre_prec, lignes_prec = sections[i - 1]
                sections[i - 1] = (titre_prec or titre, lignes_prec + lignes)
                sections.pop(i)
                i -= 1
                continue
            i += 1

        # Découpe des sections trop longues (> max_chars).
        for titre, lignes in sections:
            groupes = (
                _split_long_section(lignes, max_chars)
                if len(_section_text(lignes)) > max_chars
                else [lignes]
            )
            for grp in groupes:
                texte = _section_text(grp)
                chunks.append(
                    _build_chunk(
                        chunk_id=f"structure-{compteur:04d}",
                        variant="structure",
                        text=texte,
                        page_start=grp[0][0],
                        page_end=grp[-1][0],
                        section=titre,
                    )
                )
                compteur += 1

    return chunks


def make_chunks(pages: list[dict], variant: str) -> list[dict]:
    """Point d'entrée unique : découpe les pages selon le nom de variante demandé.

    Entrée : pages (list[dict]) issues de load_pages ; variant (str) parmi « fixed-400 »,
    « fixed-800 », « fixed-1600 » ou « structure ».
    Comment : crée les flux via make_streams puis appelle chunk_fixed ou chunk_structure
    avec les constantes de rag.config. Exemple : make_chunks(pages, "structure").
    Sortie : list[dict] des chunks pour cette variante.
    Piège : lève ValueError si variant est inconnu.
    """
    streams = make_streams(pages)
    if variant == "structure":
        return chunk_structure(streams)
    for size in FIXED_SIZES:
        if variant == f"fixed-{size}":
            return chunk_fixed(streams, size=size, overlap=FIXED_OVERLAP, variant=variant)
    raise ValueError(f"Variante inconnue : {variant!r}. Attendu : {VARIANTS}.")


def _print_report() -> None:
    pages = load_pages(DEFAULT_PAGES_PATH)
    print(f"{'Variante':<12} {'Chunks':>6} {'Med':>6} {'Max':>6} {'Barrés':>7} {'Part max':>9}")
    for variant in VARIANTS:
        chunks = make_chunks(pages, variant)
        tailles = [c["n_chars"] for c in chunks]
        avec_barres = [c for c in chunks if c["n_struck_chars"] > 0]
        part_max = max((c["n_struck_chars"] / c["n_chars"] for c in chunks), default=0.0)
        print(
            f"{variant:<12} {len(chunks):>6} {int(median(tailles)):>6} "
            f"{max(tailles):>6} {len(avec_barres):>7} {part_max * 100:>8.1f}%"
        )


if __name__ == "__main__":
    _print_report()
