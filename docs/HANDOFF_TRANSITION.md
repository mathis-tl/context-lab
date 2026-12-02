# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin d'exécution `M1b3-C` par Sonnet : protocole Option C implémenté, non commité).



## 1. Ce qui a été livré (branche `m1-rag`, non commité)

• **`rag/config.py` & `rag/embeddings.py` :** ajout de `OPTION_C_MODELS` (`gemma`, `e5`) ; `FastembedEmbedder` enrichi avec `max_tokens`, `query_prefix`, `doc_prefix`, `embed_queries`, `embed_documents` (préfixe vérifié dans `max_tokens` avec jetons spéciaux) ; `ModelTokenizer` conserve `self.path` ; `embed_in_batches` accepte `prefix` et `embed_fn`.

• **`rag/lexical.py` (nouveau) :** `tfidf_scores` en Python pur (sans `numpy`) et `mix_scores` par z-scores (`alpha=0.5`, écart nul remplacé par 1).

• **`rag/eval_option_c.py` (nouveau) :** évaluation sans fenêtres des 4 variantes (660 textes), 3 classements (`model`, `lexical`, `mix`), `passage_recall_at_5` (55 ancres), garde-fous `MAX_TEXTS` et durée projetée après `--probe-batch`.

• **`tests/test_option_c.py`, `tests/test_real_option_c.py` & `.github/workflows/option-c-eval.yml` (nouveaux) :** 6 tests locaux (dont `T-L1` = 21, 21, 25, 23 sur 40 questions), 4 tests réels sous `REAL_MODEL_TESTS=1` + `OPTION_C_MODEL`, workflow `workflow_dispatch` avec contrôle ressources (≥ 8 Go disque, ≥ 7 Go RAM).

• **Vérifications :** `.claude/check.sh` vert (**193 passed, 3 skipped**, `ruff` et `code_map.py` OK). `.venv` local : **32 Mo**. Durée réelle et scores `gemma`/`e5` dans Actions : **non mesurés**.



## 2. Points en suspens pour la prochaine session (Architecture / Mathis)

• **Revue et commit :** relire `git diff`, commiter `M1b3-C` sur `m1-rag` (aucun commit effectué), puis pousser sur accord de Mathis.

• **Lancement Actions :** lancer `option-c-eval.yml` pour `gemma` et `e5` afin de mesurer `R-C1..R-C4`, les durées réelles et les `recall@k` comparés à MiniLM.
