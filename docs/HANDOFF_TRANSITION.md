# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-16 (M5e2 implémenté en local sur `m5e-fusion`, 0 appel API).



## 1. Ce qui s'est passé

• **Snapshots figés (`data/eval/m5e-answers.jsonl`, `data/eval/m5e-ref-answers.jsonl`) :** copies octet pour octet des réponses des runs appariés `49625494974` (`fusion`, 154 202 tokens de prompt, −43,7 %) et `49628970257` (`aucune`, 274 025 tokens de prompt, 30/30 `planifier` lus dans le cache `fusion`).

• **Workflow (`.github/workflows/judge-probe.yml`) :** ajout des choix `m5e` et `m5e-ref` dans `inputs.jeu` (`options: [m2, m3, m5d, m5d-ref, m5e, m5e-ref]`, défaut `m2` inchangé), sans toucher aux caches, secret, plafonds ni expressions.

• **Tests (`tests/test_workflow_judge_probe.py`) :** `test_workflow_judge_probe_entree_jeu` mis à jour, `test_m5e_answers_fige` et `test_m5e_ref_answers_fige` ajoutés (10/10 tests verts).

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§11 M5e2), `docs/specs/spec-m3-evals.md`, `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Branche locale `main` en retard :** `m5e-fusion` partait de `5ff0693` ; avancée en fast-forward sur `origin/main` (`1dd3fc5`, PR #17) avant modification.

• **Cache LLM dans `agent-run.yml` :** la 2e ligne `llm-${{ runner.os }}-` était déjà présente dans `restore-keys` depuis M2 ; test `test_workflow_agent_run_cache_llm_repli` ajouté pour la verrouiller.



## 3. Points en suspens

• **Prochaine étape M5e2 :** 2 runs du juge (`jeu=m5e`, `jeu=m5e-ref`) via `judge-probe.yml`, lancés par Opus après accord de Mathis.

• **M6a en attente :** `.agent-work/TICKET-M6a-en-attente.md`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
