from itertools import pairwise

import pytest

from rag.chunking import chunk_fixed, chunk_structure, make_chunks, make_streams
from rag.config import DEFAULT_PAGES_PATH, FIXED_OVERLAP, FIXED_SIZES, VARIANTS
from rag.corpus import load_pages


def _page(num: int, lines: list[tuple[str, int]]) -> dict:
    return {"page": num, "lines": [{"text": t, "level": lvl} for t, lvl in lines]}


def test_make_streams_separe_pages_non_consecutives():
    pages = [_page(117, [("a", 0)]), _page(118, [("b", 0)]), _page(179, [("c", 0)])]
    streams = make_streams(pages)
    assert len(streams) == 2
    assert [p["page"] for p in streams[0]] == [117, 118]
    assert [p["page"] for p in streams[1]] == [179]


def test_make_streams_vide():
    assert make_streams([]) == []


def test_chunk_fixed_jamais_milieu_mot_et_chevauchement_min():
    mots = " ".join(f"mot{i:03d}" for i in range(120))
    streams = make_streams([_page(1, [(mots, 0)])])
    chunks = chunk_fixed(streams, size=200, overlap=120, variant="fixed-200")
    assert len(chunks) >= 2
    for c in chunks:
        assert not c["text"].startswith(" ")
        assert not c["text"].endswith(" ")
        assert c["n_chars"] == len(c["text"])
        assert c["n_chars"] <= 200
    # Vérifie que chaque coupure tombe sur un mot entier et chevauche d'au moins 120 car.
    for prev, nxt in pairwise(chunks):
        # Les premiers caractères de nxt doivent apparaître dans prev avec au moins 120 car.
        overlap_len = 0
        for k in range(120, len(prev["text"]) + 1):
            if nxt["text"].startswith(prev["text"][-k:]):
                overlap_len = k
                break
        assert overlap_len >= 120


def test_aucun_chunk_sur_deux_flux():
    p1 = _page(10, [("Premier flux court.", 0)])
    p2 = _page(20, [("Second flux court.", 0)])
    streams = make_streams([p1, p2])
    for chunks in (
        chunk_fixed(streams, size=400, overlap=120),
        chunk_structure(streams),
    ):
        assert len(chunks) == 2
        assert chunks[0]["page_start"] == 10 and chunks[0]["page_end"] == 10
        assert chunks[1]["page_start"] == 20 and chunks[1]["page_end"] == 20


def test_chunk_fixed_fenetre_dans_passage_barre():
    # Construit un texte où la fenêtre de fin (size=50) et le recul (fin - overlap)
    # tombent au milieu de passages barrés ~~...~~.
    texte = (
        "debut stable un deux trois "
        "~~premier passage barre assez long ici~~ "
        "milieu stable quatre cinq six sept huit "
        "~~deuxieme passage barre tres long aussi~~ "
        "fin stable neuf dix onze douze"
    )
    streams = make_streams([_page(1, [(texte, 0)])])
    chunks = chunk_fixed(streams, size=55, overlap=25, variant="fixed-55")
    assert len(chunks) >= 2
    for c in chunks:
        assert c["text"].count("~~") % 2 == 0
        assert "~~" not in c["embed_text"]


def test_chunk_fixed_leve_si_embed_text_vide():
    streams = make_streams([_page(1, [("~~tout est barre ici~~", 0)])])
    with pytest.raises(ValueError):
        chunk_fixed(streams, size=400, overlap=120)


def test_chunk_structure_fusion_courte_et_decoupe_longue():
    # Section 1 (< 150 car.) fusionnée avec la suivante ;
    # Section 2 (> 300 car. avec max_chars=300) coupée au niveau 3 puis aux lignes ;
    # Dernière section (< 150 car.) fusionnée avec la précédente.
    lignes = [
        ("Titre court", 1),
        ("Section principale", 2),
        ("Ligne A " + "a" * 120, 0),
        ("Sous-titre niveau 3", 3),
        ("Ligne B " + "b" * 140, 0),
        ("Ligne C " + "c" * 140, 0),
        ("Fin courte", 2),
        ("Dernier mot.", 0),
    ]
    streams = make_streams([_page(5, lignes)])
    chunks = chunk_structure(streams, split_level=2, max_chars=300, min_chars=150)
    assert all(c["n_chars"] <= 300 for c in chunks)
    # Titre court a été fusionné dans le premier chunk
    assert chunks[0]["text"].startswith("Titre court\nSection principale")
    # Fin courte a été fusionnée dans le dernier chunk
    assert chunks[-1]["text"].endswith("Fin courte\nDernier mot.")


def test_ids_uniques():
    pages = [_page(1, [("ligne " + str(i) * 30, 0) for i in range(40)])]
    streams = make_streams(pages)
    for variant in VARIANTS:
        chunks = make_chunks(pages, variant)
        ids = [c["id"] for c in chunks]
        assert len(ids) == len(set(ids))
        assert all(cid.startswith(f"{variant}-") for cid in ids)
    assert len(streams) == 1


@pytest.mark.parametrize("variant", VARIANTS)
def test_corpus_reel_invariants(variant: str):
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks = make_chunks(pages, variant)
    assert len(chunks) > 0
    ids = [c["id"] for c in chunks]
    assert len(ids) == len(set(ids))
    for c in chunks:
        assert c["variant"] == variant
        assert c["text"].count("~~") % 2 == 0
        assert "~~" not in c["embed_text"]
        assert c["embed_text"].strip() != ""
        assert c["n_chars"] == len(c["text"])
        assert c["page_start"] <= c["page_end"]
        # Aucun chunk ne traverse la coupure de flux 161 -> 179
        assert not (c["page_start"] <= 161 and c["page_end"] >= 179)


def test_corpus_reel_somme_barres_structure():
    pages = load_pages(DEFAULT_PAGES_PATH)
    chunks = make_chunks(pages, "structure")
    assert sum(c["n_struck_chars"] for c in chunks) == 1395


def test_corpus_reel_chevauchement_fixed():
    pages = load_pages(DEFAULT_PAGES_PATH)
    for size in FIXED_SIZES:
        chunks = make_chunks(pages, f"fixed-{size}")
        for prev, nxt in pairwise(chunks):
            # Même flux seulement
            if (prev["page_end"] <= 161) != (nxt["page_start"] <= 161):
                continue
            # Vérifie que le début de nxt recouvre au moins FIXED_OVERLAP car. de la fin de prev
            # et commence bien à une frontière de mot dans prev.
            overlap_k = next(
                (
                    k
                    for k in range(FIXED_OVERLAP, len(prev["text"]) + 1)
                    if nxt["text"].startswith(prev["text"][-k:])
                ),
                None,
            )
            assert overlap_k is not None
            if overlap_k < len(prev["text"]):
                assert prev["text"][-overlap_k - 1].isspace()
