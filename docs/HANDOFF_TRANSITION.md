# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-08 (M5c2 implémenté en local sur `m5c-evaluer`, 0 appel LLM).



## 1. Ce qui s'est passé

• **M5c2 implémenté sur `m5c-evaluer` (non committé, 0 appel réseau) :**
  • `lab/ablation.py` : `DEFAULT_EVALUER_CONTEXTS_PATH`, `"evaluer"` ajouté à `NIVEAUX_ORDRE`, `build_evaluer_variants` (4 politiques `ev-complet`, `ev-top3`, `ev-pert08`, `ev-tronc400` × 2 répétitions sur les 47 contextes de rang 1-2), `run_ablation(..., evaluer_contexts_path=...)` avec vérification SHA-256 des 53 entrées, parsing `assez` et option `--evaluer-contexts`.
  • `lab/evaluer_report.py` : rapport comparatif (`tokens_prompt_moyen`, `parse_errors`, `accord_rep`, `vs_m3`, `vs_complet` et détail par `rang_evaluer`).
  • `.github/workflows/ablation-run.yml` : option `evaluer` ajoutée à `niveaux` et `'data/eval/m3-evaluer-contexts.json'` dans les 3 `hashFiles` du cache.
  • Tests : `test_evaluer_variants_sizes`, `test_evaluer_plan_calls`, `test_evaluer_assez_parsing` (`tests/test_ablation.py`), `test_evaluer_report_counts` (`tests/test_evaluer_report.py`), `test_workflow_ablation_evaluer` (`tests/test_workflow_ablation.py`).

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§8 M5c2), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Décision de Mathis (08/12) :** la validation finale supprimera l'appel `evaluer` de rang 3, ignoré par le graphe (`6` appels sur `53`, `24 377` tokens soit `8,8 %` des tokens M3).

• **Tailles et budget `evaluer` (47 contextes rang 1-2 = 376 variantes) :** prompts moyens `2 805` (`ev-complet`), `1 532` (`ev-top3`), `2 264` (`ev-pert08`, `17` contextes inchangés soit `34` hits cache → `342` appels réels attendus ; plan budgétaire `uncached_count` affiche `376`), `868` (`ev-tronc400`).



## 3. Points en suspens

• **Prochaine étape M5c :** revue du diff `m5c-evaluer`, fusion sur `main` et exécution `ablation-run` (`niveaux=evaluer`) dans GitHub Actions sur accord de Mathis.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
