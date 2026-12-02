# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-11-30 (fin de `M1b1` : constantes + découpage en chunks avec double texte ; prochain ticket : `M1b2`).



## 1. Ce qui a été livré et vérifié (branche `m1-rag`, non poussée)

• **Fichiers ajoutés ou modifiés (non commités) :** `rag/config.py`, `rag/chunking.py`, `rag/textnorm.py` (`strip_strike_marks`, `drop_struck_text`), `tests/test_chunking.py`, `tests/test_textnorm.py`, `.gitignore` (`.cache/`, `results/index/`).

• **`bash .claude/check.sh` vert :** `ruff`, `166 passed` dans `pytest`, `code_map.py --check`, synchronisation Obsidian.

• **Décision D appliquée sur les passages barrés `~~…~~` :** chaque chunk porte `text` (marques `~~` conservées, utilisé pour `n_chars` et les fenêtres) et `embed_text` (`drop_struck_text(text)` sans passages barrés, lève `ValueError` si vide). Aucune coupure `chunk_fixed` ne tombe dans un passage `~~…~~`.

• **Mesures sur `data/corpus/pages.jsonl` (rapport `python -m rag.chunking`) :**
  `fixed-400` : 312 chunks (méd. 397, max 400, 33 avec barrés, part max 62,0 %) ;
  `fixed-800` : 127 chunks (méd. 798, max 800, 22 avec barrés, part max 39,0 %) ;
  `fixed-1600` : 59 chunks (méd. 1 597, max 1 600, 16 avec barrés, part max 19,4 %) ;
  `structure` : 122 chunks (méd. 604, max 1 599, 19 avec barrés, part max 46,3 %, somme `n_struck_chars` = 1 395).



## 2. Points ouverts pour M1b2

• **Prochain module (`M1b2`) :** `rag/embeddings.py` (`normalize`, `FakeEmbedder`, `FastembedEmbedder`, `embed_in_batches`), `rag/store.py` (`sqlite-vec`), `rag/eval_retrieval.py` (`chunk_hits_anchor` avec `strip_strike_marks`, `recall@k`, bootstrap, troncature) + `tests/test_eval_retrieval.py`.

• **Limites connues (inchangées depuis M1a) :** tableaux p. 147–148 hors regroupement par base et hors `~~`, ordre local p. 199–200, chemins absolus dans `docs/` à relativiser avant push public.
