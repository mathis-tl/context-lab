# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-02. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche active :** `m1-rag` (dépôt `mathis-tl/context-lab`). M0 (stack et quotas) est terminé et fusionné dans `main` (`b7eb3f4`).

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `166 passed` dans `pytest`, `code_map.py --check`, synchronisation Obsidian).

• **Où en est M1 (Pipeline RAG) :**

**1.** **Partie 1 (`M1a` — Corpus & Questions, terminé) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201) extraites en 1 425 lignes (44 passages barrés `~~…~~`), avec 40 questions et 55 ancres.

**2.** **Partie 2a (`M1b1` — Constantes & Chunking, commité `bf91abd`) :** `rag/config.py`, `rag/textnorm.py` (`strip_strike_marks`, `drop_struck_text`), `rag/chunking.py` (`fixed-400/800/1600` et `structure` avec double texte `text` / `embed_text`).

**3.** **Partie 2b (`M1b2` — Embeddings, `sqlite-vec` & `recall@k`, spec à écrire) :** `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py` + `tests/test_eval_retrieval.py`. Le modèle d'embeddings ne lit que 128 tokens par texte : la recherche passera par des fenêtres de 128 tokens (décision B du 02/12, spec M1 §2 A).



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](file:///Users/mathistelle/context-projet/docs/stack.md)** : choix techniques sourcés et quotas (M0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](file:///Users/mathistelle/context-projet/docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking avec décision D, `sqlite-vec`, `fastembed`, `recall@k`).



## 3. Prochaine étape

**1.** **Session Architecture suivante :** rédiger la spec détaillée `M1b2` puis `.agent-work/TICKET.md` selon la décision B (fenêtres de 128 tokens, score du chunk = meilleure fenêtre, `recall@k` publié en `toutes fenêtres` et `première fenêtre seule`). À trancher dans la spec : taille et chevauchement des fenêtres, critère chiffré de bascule vers l'option C.

**2.** **Après les résultats M1b2 :** si les gros chunks sont favorisés par leurs multiples fenêtres, vérifier si un modèle qui lit plus loin tient dans Actions (option C : `embeddinggemma-300m` 1,24 Go ou `multilingual-e5-large` 2,24 Go).

**3.** **Leçon de méthode notée :** `docs/stack.md` §9 (vérifier la longueur lue par le modèle d'embeddings avant de comparer des tailles de chunks).



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
