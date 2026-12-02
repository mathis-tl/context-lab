# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-02. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche active :** `m1-rag` (dépôt `mathis-tl/context-lab`). M0 (stack et quotas) est terminé et fusionné dans `main` (`b7eb3f4`).

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `187 passed, 2 skipped` dans `pytest`, `code_map.py --check`, synchronisation Obsidian). `.venv` local : **32 Mo**.

• **Où en est M1 (Pipeline RAG) :**

**1.** **Partie 1 (`M1a` — Corpus & Questions, terminé) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201) extraites en 1 425 lignes (44 passages barrés `~~…~~`), avec 40 questions et 55 ancres.

**2.** **Partie 2a (`M1b1` — Constantes & Chunking, commité `bf91abd`) :** `rag/config.py`, `rag/textnorm.py`, `rag/chunking.py` (`fixed-400/800/1600` et `structure`).

**3.** **Partie 2b (`M1b2` + `M1b2-fix` + `M1b2-fix2` — Embeddings, `sqlite-vec` & `recall@k`, implémenté, non commité) :** `rag/embeddings.py` (`ModelTokenizer`, fenêtres 126 tokens / pas 94 + raccourcissement `count` ≤ 128, garde-fou > 128), `rag/store.py`, `rag/eval_retrieval.py`, `tests/test_real_model.py` (`REAL_MODEL_TESTS=1`), `.github/workflows/embed-eval.yml`.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, éviction des caches GitHub (7 jours / 10 Go LRU) et leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking, `sqlite-vec`, `fastembed`, fenêtres ≤ 128, `recall@k`).



## 3. Prochaine étape

**1.** **Session Architecture (Opus) :** revue de `git diff`, commit atomique de `M1b2-fix` / `M1b2-fix2`, puis décision de Mathis pour pousser et lancer `embed-eval.yml` dans GitHub Actions.

**2.** **Analyse des résultats M1b2 :** vérifier le passage de `tests/test_real_model.py` dans Actions, comparer `toutes fenêtres` vs `première fenêtre seule`, croiser `recall@5` et tokens donnés à l'agent, et trancher `MiniLM` vs option C.



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
