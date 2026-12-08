# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-08 (M5b2 élagage par pertinence implémenté en local sur `m5b-pertinence`, 0 appel LLM).



## 1. Ce qui s'est passé

• **M5b1 mesuré dans Actions (`48013732960`, `9e6a015`) :** `30/30` ordres reproduits ; AUC `utile>neutre` = `0,574` (`score_question`), `0,637` (relatif au meilleur chunk), `0,644` (`score_max_requetes`), contre `0,585` pour le rang.

• **M5b2 implémenté sur `m5b-pertinence` (non committé) :** `lab/ablation.py` (`DEFAULT_RELEVANCE_PATH`, `SEUILS_PERTINENCE = (0.05, 0.08)`, `build_relevance_variants`, `run_ablation(..., relevance_path=...)`, `--relevance`), `lab/policy_report.py` (`politiques` paramétrable + `--politiques`), `.github/workflows/ablation-run.yml` (option `pertinence` + `m5-relevance-scores.json` dans les 3 `hashFiles`).

• **Tests ajoutés :** `test_relevance_variants_thresholds`, `test_relevance_variants_mismatch_raises`, `test_default_niveaux_exclude_pertinence` (`tests/test_ablation.py`), `test_policy_report_custom_policies` (`tests/test_policy_report.py`), `test_workflow_ablation_pertinence` (`tests/test_workflow_ablation.py`).

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§6 résultats M5b1 + §7 M5b2), `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Seuils pertinence M5b2 sur M3 (`30` questions) :** `120` variantes (`pert-05` garde `55,9 %` des tokens de chunks, `2` questions inchangées ; `pert-08` garde `76,2 %`, `8` questions inchangées) ; distracteur toujours gardé et au moins `1` chunk non distracteur conservé partout.

• **Cache Actions isolé par branche :** `m5b-pertinence` ne lit pas le cache de `m5-politiques`, donc les `120` variantes coûteront `120` appels dans Actions.



## 3. Points en suspens

• **Prochaine étape M5b2 :** revue du diff `m5b-pertinence`, puis sur accord de Mathis lancement du workflow `ablation-run` (`niveaux: pertinence`) et notation via `ablation-judge`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
