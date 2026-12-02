# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin d'exécution `M1b2` par Sonnet : code, tests et workflow prêts, non commités).



## 1. Ce qui a été livré (branche `m1-rag`, non commité)

• **`pyproject.toml` :** `sqlite-vec` (0.1.9) ajouté aux `dependencies` et groupe `embed = ["fastembed"]` ; `.venv` local mesuré à **32 Mo** (sans `fastembed`).

• **Sonde tokenizer (locale avec `tokenizers` sans PyTorch) :** les 128 tokens du modèle incluent bien les 2 jetons spéciaux (`<s>`, `</s>` ; 126 tokens utiles). Sur les 55 ancres (`needs[].anchor` après `strip_strike_marks`) : min **7**, médiane **11**, max **19** tokens (**0 ancre > 33**). Fenêtres mesurées (128 / 32) : `fixed-400` 313, `fixed-800` 256, `fixed-1600` 254, `structure` 260 (total **1 083** ; chevauchement 0 : 1 027 ; chevauchement 64 : 1 329).

• **Modules et tests (`M1b2`) :** `rag/config.py`, `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py`, `tests/test_embeddings.py`, `tests/test_store.py`, `tests/test_eval_retrieval.py`. `bash .claude/check.sh` vert (**177 passed, 1 skipped**).

• **Workflow Actions :** `.github/workflows/embed-eval.yml` (`workflow_dispatch`, `timeout-minutes: 15`, aucun secret, `uv sync --group embed`, caches modèle + vecteurs, budget avant calcul avec plafond 3 000 textes, résumé du job et artefact). Non lancé.

• **Docs mises à jour :** `docs/stack.md` §5 (éviction 7 jours + LRU 10 Go reconfirmée sur `docs.github.com`), `docs/specs/spec-m1-rag-pipeline.md`, `docs/STATE.md`.



## 2. Points en suspens pour la prochaine session (Architecture / Mathis)

• **Revue et commit :** relire `git diff` et les nouveaux fichiers puis commiter `M1b2` sur `m1-rag` (aucun commit effectué).

• **Lancement Actions :** pousser et lancer manuellement `embed-eval.yml` pour mesurer les vrais `recall@k` (`toutes fenêtres` vs `première fenêtre seule`) et vérifier le verdict du critère de bascule vers l'option C.

• **Limites inchangées :** tableaux p. 147–148 hors regroupement par base et hors `~~`, ordre local p. 199–200. Chemins absolus `/Users/...` dans `docs/` à relativiser avant tout push public.
