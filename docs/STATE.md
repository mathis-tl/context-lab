# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-03. Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **Branche de départ :** `main` (dépôt `mathis-tl/context-lab`), (à jour de la PR #5, `e9dd184`). M0 (`b7eb3f4`) et M1 (PR #4, commit de fusion `cc805f7`, fusionnée le 02/12) sont terminés et fusionnés. Branches gardées volontairement : `m1-rag`, `option-c-workflow`, `ci/embed-eval-workflow`, `docs/rules-etat`, `docs/passation-m1-cloture`.

• **Vérification automatique :** `bash .claude/check.sh` (`ruff`, `203 passed, 3 skipped` dans `pytest`, `code_map.py --check`, synchronisation Obsidian). `.venv` local : **32 Mo**.

• **M1 (Pipeline RAG) : terminé, fusionné.** Détail des parties :

**1.** **Partie 1 (`M1a` — Corpus & Questions, terminé) :** 68 demi-pages des *Lois du Jeu IFAB 2026/27* (p. 117–161 et 179–201) extraites en 1 425 lignes (44 passages barrés `~~…~~`), avec 40 questions et 55 ancres.

**2.** **Partie 2a (`M1b1` — Constantes & Chunking, commité `bf91abd`) :** `rag/config.py`, `rag/textnorm.py`, `rag/chunking.py` (`fixed-400/800/1600` et `structure`).

**3.** **Partie 2b (`M1b2-fix2` — Embeddings MiniLM & `recall@k`, run Actions `46926657076` vert) :** `recall@5` toutes fenêtres = 0,375 (`fixed-400`), 0,500 (`fixed-800`), 0,525 (`fixed-1600`), 0,500 (`structure`).

**4.** **Partie 2c (`M1b3-C` — Option C, mesurée, commits `4009d97` et `aa3d114` poussés, workflow sur `main` via PR #3) :** run `gemma` `46934188979` : `recall@5` du modèle seul = 0,650 (`fixed-400`), 0,675 (`fixed-800`), 0,875 (`fixed-1600`), 0,725 (`structure`), contre 0,375 à 0,525 pour MiniLM. Run `e5` `46934421970` annulé à 15 minutes, aucun résultat.

**5.** **Partie 2d (`M1b4` — Bascule vers `gemma`, commit `718708e`) :** `EMBEDDING_MODEL` basculé sur `google/embeddinggemma-300m` (768 dim, 2 048 tokens, préfixes `query`/`text`), `eval_retrieval.py` vectorise le chunk entier (1 vecteur de rang 0 dans `sqlite-vec`), empreinte de cache isolée par modèle et préfixe, tests `test_real_model.py` (R-G1 à R-G5) verts dans Actions (runs `46984583641` et `46985891650`). `recall@5` du pipeline = 0,650 / 0,675 / 0,875 / 0,725 (`fixed-400` / `fixed-800` / `fixed-1600` / `structure`), identique à l'option C. Poids : `onnx-community/embeddinggemma-300m-ONNX` via `fastembed` 0.9.1, non gated. Licence « gemma » acceptée par Mathis le 02/12 (conditions non relues par l'IA).

**6.** **Partie 2e (`M1b5` — Reprise sans perte & arrêt propre, commit `718708e`) :** sauvegarde atomique du cache après chaque lot (`on_batch` + `os.replace`), `--deadline-seconds` (défaut 780 s, sortie code 3 sur `DeadlineReached`), `actions/cache/restore@v4` + `actions/cache/save@v4` (`if: always()`, clé suffixée `${{ github.run_id }}`) dans `embed-eval.yml` et `option-c-eval.yml`, et garde-fou de durée par caractères sur échantillon réparti (8 textes/variante) dans `eval_option_c.py`. Acceptation H6 vérifiée dans Actions : run 1 arrêté en code 3 après 256 textes sur 312, run 2 reprend avec `cached` > 0 (`fixed-400` : 96 calculés, 256 en cache). Seul `embed-eval.yml` a tourné ; `option-c-eval.yml` n'a pas été relancé.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, éviction des caches GitHub (7 jours / 10 Go LRU) et leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : spécification complète du jalon M1 (corpus, questions, chunking, `sqlite-vec`, `fastembed`, `recall@k`, protocole Option C ; modèle gemma, fenêtres abandonnées).



## 3. Prochaine étape

**1.** **M2 — Agent LangGraph (planifier, récupérer, outil, répondre avec sources, trace complète par appel LLM) :** non démarré. Règle : d'abord une sonde Python courte en lecture seule sur ce qui n'est pas prouvé (appel réel de l'agent Gemini 3.1 Flash Lite, forme des traces, quotas du jour), présentée en 4 blocs Parnas, puis décision de Mathis, puis ticket. Aucun ticket M2 n'est rédigé.

**2.** **Choix de la taille de chunk :** renvoyé à M5 (il faut l'agent M2 et le juge M3 pour mesurer la qualité des réponses) : `fixed-1600` 0,875 pour 2 105 tokens donnés à l'agent (k = 5), `structure` 0,725 pour 828 tokens.

**3.** **Avant de rendre le dépôt public :** relire les conditions Gemma (`https://ai.google.dev/gemma/terms`, redirigé vers `gemma.ai`, non confirmé officiel par l'IA).

**4.** **Branches :** décider plus tard de la suppression des 5 branches gardées.



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée (secret GitHub déjà posé).

**3.** Plus tard : relancer `gh workflow run quota-probe.yml` (depuis `main`) pour re-tester le taux de 503 de Gemma 4 31B.
