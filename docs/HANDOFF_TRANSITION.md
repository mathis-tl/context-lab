# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin de `M1b5` : reprise sans perte, arrêt propre code 3 et garde-fou par caractères codés en local, `check.sh` vert).



## 1. Ce qui s'est passé

• **Commits sur `m1-rag` (poussés) :** `4009d97` (code, tests, workflow `option-c-eval.yml`) et `aa3d114` (docs). PR #3 (workflow seul, branche `option-c-workflow`) fusionné par Mathis dans `main` (`10c1f96`). GitHub a mis environ 2 minutes à enregistrer le workflow après la fusion.

• **Run `gemma` (`46934188979`, vert, 99 s, 0 appel API) :** `recall@5` du modèle seul sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), **0,875 (`fixed-1600`)**, 0,725 (`structure`). Référence MiniLM avec fenêtres : 0,375, 0,500, 0,525, 0,500. `fixed-1600` : intervalle bootstrap à 95 % [0,750 ; 0,975]. Questions simples 23/25 et multi 12/15 en `fixed-1600`. Tokens donnés à l'agent (k = 5) : 522, 1 055, 2 105, 828 (`fixed-400`, `fixed-800`, `fixed-1600`, `structure`). Tests réels R-C1 à R-C4 verts.

• **Mots (TF-IDF) et mélange 0,5 avec `gemma` :** mots seuls 21, 21, 25, 23 questions sur 40 ; mélange 25, 26, 32, 26, donc inférieur au modèle seul (26, 27, 35, 29). Mélange non retenu.

• **Run `e5` (`46934421970`) :** annulé à la limite de 15 minutes. Tests réels passés en 7 min 39 s, évaluation coupée après 7 min 26 s. **Aucun résultat `e5`.**

• **Décision A (Mathis, 02/12) :** `gemma` seul sans mots devient le modèle de recherche de M1. `e5` n'est pas mesuré.



## 2. Points en suspens

• **Bascule vers `gemma` (`M1b4`, local, non commité) :** `rag/config.py` (`EMBEDDING_MODEL`, `EMBEDDING_DIM=768`, `EMBEDDING_MAX_TOKENS=2048`, préfixes lus depuis `OPTION_C_MODELS["gemma"]`), `rag/embeddings.py` (`FastembedEmbedder` préfixé par défaut, `make_fingerprint` inclut `max_tokens` et `prefix`), `rag/eval_retrieval.py` (chunk entier via `embed_documents`, questions via `embed_queries`, 1 ligne rang 0 dans `sqlite-vec` 768 dim), `.github/workflows/embed-eval.yml` et `tests/test_real_model.py` (R-G1 à R-G5). `bash .claude/check.sh` vert (`196 passed, 3 skipped`), `.venv` inchangé (32 Mo).

• **Reprise sans perte & arrêt propre (`M1b5`, local, non commité) :** `rag/embeddings.py` (`DeadlineReached`, `on_batch` et `deadline`/`clock` dans `embed_in_batches`, `save_vector_cache` atomique via fichier temporaire + `os.replace`), `rag/eval_retrieval.py` et `rag/eval_option_c.py` (`--deadline-seconds` défaut 780 s, sauvegarde par lot + finale, sortie code 3 ; garde-fou `eval_option_c.py` réparti 8 textes/variante et projeté par caractères), `.github/workflows/embed-eval.yml` et `option-c-eval.yml` (`actions/cache/restore@v4` + `actions/cache/save@v4` avec `if: always()` et clé suffixée `github.run_id`, taille JSON dans le résumé). `bash .claude/check.sh` vert (`203 passed, 3 skipped`), `.venv` inchangé (32 Mo).

• **Run `embed-eval.yml` (M1b4 + acceptation H6 M1b5) :** à lancer manuellement sur GitHub Actions après accord explicite et commit/push de Mathis (1 run avec `deadline_seconds=20` puis reprise par défaut avec `require_cached=true`).

• **Marge statistique :** 40 questions, une question = 2,5 points ; seul l'écart de `fixed-1600` aux autres variantes est net, pas celui entre `fixed-400`, `fixed-800` et `structure`.

• **Choix de la taille de chunk :** non tranché (`fixed-1600` 0,875 pour 2 105 tokens, `structure` 0,725 pour 828 tokens) ; à arbitrer par la courbe qualité / tokens de M5.

• **Hygiène :** URL du PDF IFAB dans `data/corpus/SOURCE.md`, clé de test du 27/11 à vérifier révoquée, relancer `quota-probe` depuis `main`. Branche distante `option-c-workflow` à supprimer si Mathis le souhaite.
