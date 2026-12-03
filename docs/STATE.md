# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-03. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche de départ :** `main` (dépôt `mathis-tl/context-lab`), à jour de la PR #5 (`e9dd184`). M0 (`b7eb3f4`) et M1 (PR #4, `cc805f7`) sont terminés et fusionnés.

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `218 passed, 4 skipped` dans `pytest`, `code_map.py --check`, synchronisation Obsidian). `.venv` local : **73 Mo**, **44 paquets** (sans `embed`, après ajout de `langgraph==1.2.24`, +41 Mo).

• **M1 (Pipeline RAG) : terminé, fusionné.** Corpus 68 demi-pages, 40 questions / 55 ancres, embeddings `google/embeddinggemma-300m` (768 dim), `recall@5` = 0,650 (`fixed-400`), 0,675 (`fixed-800`), 0,875 (`fixed-1600`), 0,725 (`structure`).

• **M2 (Agent LangGraph) : implémenté en local, en attente d'acceptation Actions.**
  `agent/config.py`, `agent/llm.py`, `agent/trace.py`, `agent/graph.py`, `agent/run.py`, `.github/workflows/agent-run.yml` (entrée `real_tests` pour le run A), tests locaux (`test_agent_*.py`, 15 tests verts) et test réel (`tests/test_real_agent.py`, interrupteur `REAL_LLM_TESTS=1`). Aucun appel API réel ni commit effectué par la session d'exécution.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, éviction des caches GitHub (7 jours / 10 Go LRU) et leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : spécification de l'agent LangGraph M2 (graphe, format de trace, cache, budget, reprise).



## 3. Prochaine étape

**1.** **Acceptation M2 dans Actions (par Opus, après accord de Mathis) :**
  - Branche jetable + `tests/test_real_agent.py` (`REAL_LLM_TESTS=1`, 3 questions, <= 15 appels, mesure H2 et taux JSON H3).
  - Run complet `agent-run.yml` (`max_calls=200`, reprise si code 3), puis relance avec `require_zero_calls=true` (H5).

**2.** **M3 (Évals et juge calibré) :** à démarrer après acceptation M2.

**3.** **Choix de la taille de chunk :** renvoyé à M5.

**4.** **Avant de rendre le dépôt public :** relire les conditions Gemma (`https://ai.google.dev/gemma/terms`).



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
