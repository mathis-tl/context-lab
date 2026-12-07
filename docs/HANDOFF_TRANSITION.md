# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-07 (M5a résultats consignés + M5b1 sonde des scores de similarité implémentée en local, 0 appel LLM).



## 1. Ce qui s'est passé

• **Résultats M5a consignés :** `180/180` réponses (4 runs, `204` appels) et `180/180` notes (10 passages juge, contrôle `47882467555` à `0` appel), commits `09c5056` et `e81da56`. Sur `25` questions stables, baisses vs M3 (`rep-1`/`rep-2`) : `complet` `0/0` (`3 114` tokens moyens), `top-5` `9/9` (`2 314`, `−26 %`), `top-3` `11/12` (`1 530`, `−51 %`), `oracle` `6/8` (`939`, `−70 %`).

• **Sonde M5b1 ajoutée sur `m5-politiques` (non committée) :** `lab/relevance_probe.py` (`parse_history_queries`, `simulate_context_order`, `compute_relevance_scores`, CLI `--out` / `--fake`), `.github/workflows/relevance-probe.yml` (`workflow_dispatch` seul, sans secret, `tests/test_real_relevance.py` puis CLI puis upload `relevance-scores`).

• **Tests ajoutés :** `tests/test_relevance_probe.py` (`test_parse_history_all_contexts`, `test_simulated_order_fake_embedder`, `test_relevance_scores_shape_fake`, `test_relevance_probe_cli_exit_codes`), `tests/test_workflow_relevance_probe.py` (`test_workflow_relevance_probe_guards`), `tests/test_real_relevance.py` (`test_relevance_reproduces_m3_order`, `REAL_MODEL_TESTS=1`).

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§5 M5a + §6 M5b1), `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Bilan M5a :** `top-5` fait `0` baisse sur les `22` réponses à prompt identique au complet, et `18` baisses sur les `28` à prompt réduit ; `oracle` baisse quand il ne garde que `1` à `2` chunks sur `6` à `10` (perte de redondance). Aucune des 3 politiques ne conserve la qualité.

• **Validation locale M5b1 :** les `30` segments `history` M3 contiennent `53` requêtes (`30` `planifier` en tête + `23` `outil: chercher`, `0` `lire_page`), `225` chunks au total (`47` distincts sur les `59` `fixed-1600`).



## 3. Points en suspens

• **Prochaine étape M5b1 :** revue du diff `m5-politiques`, puis sur accord de Mathis lancement du workflow `relevance-probe` (0 appel LLM) et décision M5b2 sur les scores obtenus.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
