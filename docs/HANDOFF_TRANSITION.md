# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-09 (M5d1 implémenté en local sur `m5d-validation`, 0 appel LLM).



## 1. Ce qui s'est passé

• **Politique `evaluer-m5` implémentée dans l'agent (`m5d-validation`, non committé, 0 appel réseau) :**
  • `agent/config.py` : `POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5")` et `SEUIL_PERT_EVALUER = 0.08`.
  • `agent/graph.py` : `filtre_pertinence`, `scores_question` (cosinus sans import `lab/`), et `build_agent_graph(..., politique="aucune")` appliquant R1 (saut du 3e `evaluer` dès `tours >= max_tours`) et R2 (`ev-pert08` au 1er `evaluer` quand `tours == 0`, sans modifier `state["chunks"]`).
  • `agent/run.py` : option `--politique` transmise à `build_agent_graph` et clé `"politique"` ajoutée à `summary.json`.
  • `.github/workflows/agent-run.yml` : entrée `politique` passée par `env` (`--politique "$POLITIQUE"`) et artefact `agent-run-results-m3-evaluer-m5` si `questions == 'data/questions-m3.json'` et `politique == 'evaluer-m5'`.
  • Tests ajoutés : `test_filtre_pertinence_regles`, `test_filtre_pert08_reproduit_m5c`, `test_m5_saute_troisieme_evaluer`, `test_m5_filtre_seulement_premier_evaluer`, `test_politique_inconnue_refusee`, `test_run_politique_summary`, `test_workflow_agent_run_politique`, et `test_agent_scores_match_relevance` (`REAL_MODEL_TESTS=1`).

• **Docs mis à jour sur place :** `docs/specs/spec-m2-agent.md`, `docs/specs/spec-m5-politiques.md` (§9 M5d1), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Couverture locale de R2 :** `filtre_pertinence` sur les `30` contextes `evaluer` de rang 1 (`data/eval/m3-evaluer-contexts.json`) et les scores `m5-relevance-scores.json` reproduit exactement `ev-pert08-rep-1` (`30/30`), avec une marge minimale au seuil mesurée à `3,93e-5`.



## 3. Points en suspens

• **Prochaine étape M5d :** revue du diff `m5d-validation` (dont `.github/workflows/agent-run.yml`), exécution de `relevance-probe.yml` (vérifie `test_agent_scores_match_relevance` avec `FastembedEmbedder`), puis run de validation `agent-run.yml` (`questions=data/questions-m3.json`, `politique=evaluer-m5`) sur accord de Mathis.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
