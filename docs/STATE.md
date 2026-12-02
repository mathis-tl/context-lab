# STATE — Routeur du projet Context Lab

Mis à jour : 2026-11-30. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche active :** `m1-rag` (dépôt `mathis-tl/context-lab`). M0 (stack et quotas) est terminé et fusionné dans `main` (`b7eb3f4`).

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `166 passed` dans `pytest`, `code_map.py --check`, synchronisation Obsidian).

• **Où en est M1 (Pipeline RAG) :**

**1.** **Partie 1 (`M1a` — Corpus & Questions, terminé) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201) extraites en 1 425 lignes (44 passages barrés `~~…~~`), avec 40 questions et 55 ancres.

**2.** **Partie 2a (`M1b1` — Constantes & Chunking, fait, non commité) :** `rag/config.py`, `rag/textnorm.py` (`strip_strike_marks`, `drop_struck_text`), `rag/chunking.py` (`fixed-400/800/1600` et `structure` avec double texte `text` / `embed_text`).

**3.** **Partie 2b (`M1b2` — Embeddings, `sqlite-vec` & `recall@k`, à faire) :** `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py` + `tests/test_eval_retrieval.py`.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](file:///Users/mathistelle/context-projet/docs/stack.md)** : choix techniques sourcés et quotas (M0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](file:///Users/mathistelle/context-projet/docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking avec décision D, `sqlite-vec`, `fastembed`, `recall@k`).



## 3. Prochaine étape

**1.** Revue du diff `M1b1` par l'Architecte, commit atomique, puis rédaction du ticket `M1b2` (embeddings + `sqlite-vec` + `recall@k`).



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
