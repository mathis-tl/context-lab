# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin d'exécution `M1b2-fix2` par Sonnet : fenêtres ≤ 128 tokens garanties après retokenisation, non commité).



## 1. Ce qui a été livré (branche `m1-rag`, non commité)

• **`rag/embeddings.py` :** `make_windows` accepte `count` (optionnel) et raccourcit `fin` d'un token à la fois tant que `count(texte_fenêtre) > window_tokens`, avec borne de sécurité et `ValueError` si `fin <= debut` ou `fin <= debut + pas` (aucun trou silencieux).

• **`rag/eval_retrieval.py` :** `evaluate_variant` accepte `count` ; `run_evaluation(use_fastembed=True)` passe `count_tokens(..., add_special_tokens=True)` au budget et à `evaluate_variant`.

• **`tests/test_embeddings.py` :** ajout de T1–T5 (T1 vu rouge avant correction puis vert ; recomptage, borne de sécurité, couverture `[0, 600)`, extrait exact) ; suppression de l'ancien `test_real_tokenizer_windows_under_128_tokens` (`skipif`).

• **`tests/test_real_model.py` & `.github/workflows/embed-eval.yml` :** tests modèle réel sur tous les chunks des 4 variantes et les 55 ancres + `test_truncation_point_matches_model` sous interrupteur strict `REAL_MODEL_TESTS=1`. Workflow mis à jour avec `uv sync --group dev --group embed` et étape bloquante `pytest tests/test_real_model.py -q`.

• **Vérifications :** `bash .claude/check.sh` vert (**187 passed, 2 skipped**). Interrupteur strict vérifié en local (`REAL_MODEL_TESTS=1` -> `ModuleNotFoundError`, absent -> `1 skipped`). `.venv` : **32 Mo**. Nombre de fenêtres par variante avec `count` : **non mesuré** en local.



## 2. Points en suspens pour la prochaine session (Architecture / Mathis)

• **Revue et commit :** relire `git diff`, commiter `M1b2-fix` + `M1b2-fix2` sur `m1-rag` (aucun commit effectué), puis pousser sur accord de Mathis.

• **Lancement Actions :** lancer manuellement `embed-eval.yml` pour exécuter `tests/test_real_model.py` (notamment `test_truncation_point_matches_model` et R3 sur les 55 ancres) puis obtenir les mesures `recall@k` valides.
