# STATE — Routeur du projet Context Lab

Mis à jour : 2026-11-30. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche active :** `m1-rag` (dépôt `mathis-tl/context-lab`). M0 (stack et quotas) est terminé et fusionné dans `main` (`b7eb3f4`).

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `160 passed` dans `pytest`, `code_map.py --check`, synchronisation Obsidian).

• **Où en est M1 (Pipeline RAG) :**

**1.** **Partie 1 (Corpus & Questions — `rag/extract_pdf.py`, `rag/corpus.py`, `rag/questions.py`, `rag/textnorm.py`) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201, PDF hors dépôt dans `~/Downloads/Lois du Jeu 2026_27_pages doubles.pdf`) extraites en 1 432 lignes (`niveaux 0/1/2/3` + 11 lignes de tableaux) avec 40 questions dotées d'ancres et de réponses (`answer`). Complétude : 68/68 pages à $\le 2\text{ \%}$ d'écart.

**2.** **Partie 2 (Chunking, Index & `recall@k` — à faire ensuite) :** `rag/chunking.py`, `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py` pas encore codés.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](file:///Users/mathistelle/context-projet/docs/stack.md)** : choix techniques sourcés et quotas (M0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](file:///Users/mathistelle/context-projet/docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking `fixed-400/800/1600` vs `structure`, `sqlite-vec`, `fastembed`, `recall@k`).



## 3. Décision ouverte immédiate (à trancher par Mathis)

**1.** **Finir le peaufinage PDF ou passer à M1b (Chunking & `recall@k`) ?** Une sonde a montré que le décalage vertical `top` de `pdfplumber` varie selon la police (`+13,2 pt` en Cambria contre `−6,3 pt` en Cambria-Bold), ce qui cache ~5 passages barrés, 11 puces isolées et 4 fins de lignes en bas de page. À trancher : lancer d'abord une sonde courte sur la ligne de base (`page.height - matrix[5]`) pour corriger ces derniers détails, OU valider l'extraction actuelle (déjà complète à $\ge 98\text{ \%}$ sur 68 pages) et passer au chunking/retrieval (M1b).



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
