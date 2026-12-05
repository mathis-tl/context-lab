# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution : M4b livré localement).



## 1. Ce qui s'est passé

• **Workflow manuel M4b (`.github/workflows/ablation-run.yml`) :** créé avec déclenchement `workflow_dispatch` (`niveaux`, `max_calls`, `deadline_seconds`, `require_zero_calls`), installation `--group dev` seule, cache LLM cumulatif `.cache/ablation-llm.json`, tolérance du code de sortie `3` (arrêt partiel borné) et résumé `summary.json`.

• **Tests workflow (`tests/test_workflow_ablation.py`) :** 7 tests ajoutés (entrées, secret limité au seul pas de lancement, passage par `env`, cache cumulatif, acceptation du code `3`, absence de `fastembed`/`--group embed`, et vérification des volumes `120` et `225` via `build_variants`).

• **Documentation :** `docs/specs/spec-m4-ablations.md` (section M4b et séquence des 4 lancements), `docs/STATE.md` et ce handoff mis à jour.



## 2. Découvertes

• **Volumes vérifiés sur les 30 contextes figés :** `build_variants` produit exactement `120` variantes `bruit`+`groupe` (défaut `max_calls`) et `225` variantes `chunk`.



## 3. Points en suspens

• **Revue M4b (Opus) :** valider `git diff` sur `.github/workflows/ablation-run.yml` (accord visuel de Mathis requis avant push/merge), puis lancer la séquence des 4 runs sur accord explicite.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
