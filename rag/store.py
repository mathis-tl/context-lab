"""Base vectorielle SQLite (sqlite-vec) indexée par fenêtres de chunks."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import sqlite_vec
from sqlite_vec import serialize_float32


def _connect(db_path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(str(db_path))
    conn.row_factory = sqlite3.Row
    conn.enable_load_extension(True)
    sqlite_vec.load(conn)
    conn.enable_load_extension(False)
    return conn


def build_index(
    db_path: Path,
    chunks: list[dict],
    window_vectors: list[tuple[str, int, list[float]]],
    dim: int,
) -> Path:
    """Construit l'index sqlite-vec d'une variante à partir des vecteurs de fenêtres.

    Entrée : db_path (Path) du fichier SQLite à créer/remplacer ; chunks (list[dict]) ;
    window_vectors (list[tuple[str, int, list[float]]]) de (chunk_id, rang_fenetre, vec) ;
    dim (int > 0, dimension des vecteurs).
    Comment : crée trois tables (chunks, windows, et table virtuelle vec_windows en L2 sur
    vecteurs normalisés) dans un seul fichier SQLite. Exemple : 127 chunks de fixed-800
    avec 256 fenêtres produisent 127 lignes dans chunks et 256 vecteurs dans vec_windows.
    Sortie : Path du fichier SQLite créé.
    Piège : écrase db_path s'il existe déjà ; lève ValueError si dim <= 0.
    """
    if dim <= 0:
        raise ValueError("dim doit être strictement positif.")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    conn = _connect(db_path)
    try:
        conn.execute(
            """
            CREATE TABLE chunks (
                id TEXT PRIMARY KEY,
                variant TEXT NOT NULL,
                text TEXT NOT NULL,
                embed_text TEXT NOT NULL,
                page_start INTEGER NOT NULL,
                page_end INTEGER NOT NULL,
                section TEXT NOT NULL,
                n_chars INTEGER NOT NULL,
                n_struck_chars INTEGER NOT NULL
            )
            """
        )
        conn.execute(
            """
            CREATE TABLE windows (
                rowid INTEGER PRIMARY KEY AUTOINCREMENT,
                chunk_id TEXT NOT NULL,
                rang_fenetre INTEGER NOT NULL
            )
            """
        )
        conn.execute(f"CREATE VIRTUAL TABLE vec_windows USING vec0(embedding float[{dim}])")

        conn.executemany(
            """
            INSERT INTO chunks (
                id, variant, text, embed_text, page_start, page_end, section, n_chars, n_struck_chars
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    c["id"],
                    c["variant"],
                    c["text"],
                    c["embed_text"],
                    c["page_start"],
                    c["page_end"],
                    c["section"],
                    c["n_chars"],
                    c["n_struck_chars"],
                )
                for c in chunks
            ],
        )

        for rowid, (chunk_id, rang, vec) in enumerate(window_vectors, start=1):
            conn.execute(
                "INSERT INTO windows (rowid, chunk_id, rang_fenetre) VALUES (?, ?, ?)",
                (rowid, chunk_id, rang),
            )
            conn.execute(
                "INSERT INTO vec_windows (rowid, embedding) VALUES (?, ?)",
                (rowid, serialize_float32(vec)),
            )
        conn.commit()
    finally:
        conn.close()
    return db_path


def search(
    db_path: Path,
    query_vector: list[float],
    k: int = 5,
    first_window_only: bool = False,
) -> list[dict]:
    """Recherche les k meilleurs chunks pour un vecteur requête normalisé.

    Entrée : db_path (Path) de l'index SQLite ; query_vector (list[float] normalisé) ;
    k (int > 0, défaut 5) ; first_window_only (bool, défaut False : toutes fenêtres).
    Comment : interroge vec_windows (distance L2 sur vecteurs unitaires, convertie en
    cosinus = 1 - d² / 2), ne garde que rang_fenetre == 0 si first_window_only est vrai,
    puis attribue à chaque chunk le score de sa meilleure fenêtre et renvoie le chunk
    entier (text). Exemple : si la fenêtre 1 d'un chunk bat sa fenêtre 0, c'est la fenêtre
    1 qui classe le chunk en mode toutes fenêtres.
    Sortie : list[dict] d'au plus k chunks triés par score décroissant, avec les champs
    « score » et « winning_window ».
    Piège : lève ValueError si k <= 0.
    """
    if k <= 0:
        raise ValueError("k doit être strictement positif.")
    conn = _connect(db_path)
    try:
        total_windows = conn.execute("SELECT COUNT(*) FROM windows").fetchone()[0]
        if total_windows == 0:
            return []
        rows = conn.execute(
            """
            SELECT v.rowid, v.distance, w.chunk_id, w.rang_fenetre
            FROM vec_windows v
            JOIN windows w ON w.rowid = v.rowid
            WHERE v.embedding MATCH ? AND k = ?
            ORDER BY v.distance
            """,
            (serialize_float32(query_vector), total_windows),
        ).fetchall()

        meilleurs: dict[str, tuple[float, int]] = {}
        for r in rows:
            rang = int(r["rang_fenetre"])
            if first_window_only and rang != 0:
                continue
            chunk_id = str(r["chunk_id"])
            score = 1.0 - (float(r["distance"]) ** 2) / 2.0
            if chunk_id not in meilleurs or score > meilleurs[chunk_id][0]:
                meilleurs[chunk_id] = (score, rang)

        top_ids = sorted(meilleurs.items(), key=lambda item: item[1][0], reverse=True)[:k]
        if not top_ids:
            return []

        placeholders = ",".join("?" for _ in top_ids)
        chunk_rows = {
            row["id"]: dict(row)
            for row in conn.execute(
                f"SELECT * FROM chunks WHERE id IN ({placeholders})",
                [cid for cid, _ in top_ids],
            ).fetchall()
        }
        resultats: list[dict] = []
        for cid, (score, rang) in top_ids:
            item = dict(chunk_rows[cid])
            item["score"] = score
            item["winning_window"] = rang
            resultats.append(item)
        return resultats
    finally:
        conn.close()
