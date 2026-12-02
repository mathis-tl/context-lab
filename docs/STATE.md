# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-02. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche active :** `m1-rag` (dépôt `mathis-tl/context-lab`). M0 (stack et quotas) est terminé et fusionné dans `main` (`b7eb3f4`).

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `177 passed, 1 skipped` dans `pytest`, `code_map.py --check`, synchronisation Obsidian). `.venv` local : **32 Mo**.

• **Où en est M1 (Pipeline RAG) :**

**1.** **Partie 1 (`M1a` — Corpus & Questions, terminé) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201) extraites en 1 425 lignes (44 passages barrés `~~…~~`), avec 40 questions et 55 ancres.

**2.** **Partie 2a (`M1b1` — Constantes & Chunking, commité `bf91abd`) :** `rag/config.py`, `rag/textnorm.py`, `rag/chunking.py` (`fixed-400/800/1600` et `structure`).

**3.** **Partie 2b (`M1b2` — Embeddings, `sqlite-vec` & `recall@k`, implémenté, non commité) :** `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py`, `.github/workflows/embed-eval.yml` et 3 fichiers de tests. Sonde validée : 55 ancres <= 19 tokens (max <= 33), 1 083 fenêtres au total.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](file:///Users/mathistelle/context-projet/docs/stack.md)** : choix techniques sourcés, quotas et règle d'éviction des caches GitHub (7 jours / 10 Go LRU).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](file:///Users/mathistelle/context-projet/docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking, `sqlite-vec`, `fastembed`, fenêtres 128/32, `recall@k`).



## 3. Prochaine étape

**1.** **Session Architecture (Opus) :** revue de `git diff`, commit atomique de `M1b2`, puis décision de Mathis pour lancer `embed-eval.yml` dans GitHub Actions.

**2.** **Analyse des résultats M1b2 :** comparer `toutes fenêtres` vs `première fenêtre seule`, croiser `recall@5` et tokens donnés à l'agent, et trancher le maintien de `MiniLM` ou la bascule vers l'option C (`embeddinggemma-300m` / `multilingual-e5-large`).



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
