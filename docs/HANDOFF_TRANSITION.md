# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-07 (M5a : politiques top-3, top-5 et oracle, rapport comparatif et workflows).



## 1. Ce qui s'est passé

• **Code modifié/ajouté sur `m5-politiques` (0 appel API, non committé) :** `lab/ablation.py` (`NIVEAUX_M4`, `politique` dans `NIVEAUX_ORDRE`, `build_policy_variants`, `--importance`), `lab/ablation_judge.py` (`notes_par_niveau` initialisé sur `NIVEAUX_M4`), `lab/policy_report.py` (nouveau rapport comparatif).

• **Workflows modifiés :** `.github/workflows/ablation-run.yml` (option `politique` + `m4-chunk-importance.json` dans `hashFiles`) et `.github/workflows/ablation-judge.yml` (entrée `answers` passée par `env` à `--answers` et hashée par `hashFiles(inputs.answers)` dans les 3 clés de cache).

• **Tests et docs :** 7 nouveaux tests exigés + tests workflow mis à jour ; `docs/specs/spec-m5-politiques.md` créé ; `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md` mis à jour sur place.



## 2. Découvertes

• **Initialisation de `notes_par_niveau` dans `lab/ablation_judge.py` :** après ajout de `"politique"` à `NIVEAUX_ORDRE`, `notes_par_niveau` incluait `"politique"` à zéro même sur des réponses M4, ce qui cassait `test_ablation_judge_notes_par_niveau` ; initialiser sur `NIVEAUX_M4` (avec `setdefault` conservé) garde la compatibilité M4 et supporte `politique`.

• **Volumes M5a mesurés localement :** `180` variantes (`60` par politique), `28` prompts identiques au complet (`13` `top-5` + `1` `oracle`, soit `152` appels prévus avec cache M4 ; `180` sans cache, `630 000` tokens estimés par `--max-calls 0`).



## 3. Points en suspens

• **Revue M5a et fusion PR `m5-politiques` → `main` :** vérifier le diff (dont les deux workflows critiques) avant accord de Mathis pour lancer `ablation-run` (`politique`) puis `ablation-judge`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
