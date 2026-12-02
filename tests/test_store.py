"""Tests unitaires pour rag/store.py (index sqlite-vec par fenêtres et recherche)."""

from pathlib import Path

from rag.embeddings import FakeEmbedder, make_windows
from rag.store import build_index, search


def _make_sample_chunk(chunk_id: str, text: str) -> dict:
    return {
        "id": chunk_id,
        "variant": "fixed-800",
        "text": text,
        "embed_text": text,
        "page_start": 120,
        "page_end": 120,
        "section": "Hors-jeu",
        "n_chars": len(text),
        "n_struck_chars": 0,
    }


def test_store_best_window_and_first_window_only(tmp_path: Path):
    emb = FakeEmbedder()
    # Chunk A : la cible est dans la 2e fenêtre (tokens 120..140)
    mots_a = ["bruit"] * 130 + ["gardien", "surface", "penalite", "arbitre"] * 5
    chunk_a = _make_sample_chunk("fixed-800-0001", " ".join(mots_a))

    # Chunk B : bruit uniquement
    mots_b = ["autre", "sujet", "terrain", "ballon"] * 40
    chunk_b = _make_sample_chunk("fixed-800-0002", " ".join(mots_b))

    chunks = [chunk_a, chunk_b]
    window_vectors = []
    for c in chunks:
        wins = make_windows(c["embed_text"], window_tokens=128, overlap=32)
        vecs = emb.embed([w[2] for w in wins])
        for rang, vec in enumerate(vecs):
            window_vectors.append((c["id"], rang, vec))

    db_path = tmp_path / "test.sqlite"
    build_index(db_path, chunks, window_vectors, dim=emb.dim)

    q_vec = emb.embed(["gardien surface penalite arbitre"])[0]

    # Mode toutes fenêtres : chunk A doit gagner grâce à sa fenêtre 1
    res_all = search(db_path, q_vec, k=2, first_window_only=False)
    assert res_all[0]["id"] == "fixed-800-0001"
    assert res_all[0]["winning_window"] == 1
    assert res_all[0]["text"] == chunk_a["text"]

    # Mode première fenêtre seule : la fenêtre 1 de A est ignorée (sa fenêtre 0 n'a que "bruit")
    res_first = search(db_path, q_vec, k=2, first_window_only=True)
    assert all(r["winning_window"] == 0 for r in res_first)
    # Sur la fenêtre 0, A n'a que "bruit" (score <= 0 par rapport à la requête ou différent de la fenêtre 1)
    assert res_first[0]["score"] < res_all[0]["score"]
