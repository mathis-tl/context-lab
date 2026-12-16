# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-16 (M5e3 implémenté en local sur `m5e-fusion`, 0 appel API).



## 1. Ce qui s'est passé

• **Notes M5e figées (`data/eval/judge-m5e-notes.jsonl`, `data/eval/judge-m5e-ref-notes.jsonl`) :** copies octet pour octet des artefacts des runs du juge `49761587501` (`fusion`, 1,333) et `49761904471` (`aucune`, 1,400) ; 25/30 identiques, baisses `m16`, `m19`, `m20`, `m25`, hausse `m07`.

• **Politique `fusion-2` (`agent/config.py`, `agent/graph.py`, `.github/workflows/agent-run.yml`) :** 1er `evaluer` (`tours == 0`) strictement identique à `aucune` (`sys-eval`, sans élagage `pert-08`), fusion activée au 2e `evaluer` (`tours >= 1`, `sys-eval-fusion`) et R1 appliqué ; artefact `agent-run-results-m3-fusion-2` ajouté en tête dans `agent-run.yml`.

• **Tests (`tests/test_workflow_judge_probe.py`, `tests/test_agent_graph.py`, `tests/test_workflows.py`) :** ajout de `test_m5e_notes_figees`, `test_fusion2_premier_evaluer_identique_aucune`, `test_fusion2_chemins`, `test_fusion2_repli_vers_repondre` et mise à jour de `test_workflow_agent_run_politique`.

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§11 M5e3), `docs/specs/spec-m2-agent.md`, `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Cause des baisses de `fusion` (H2) :** sur les traces appariées (`49625494974` vs `49628970257`), 3 questions (`m16`, `m19`, `m20`) passent de `chercher` à `assez` dès le 1er `evaluer` et perdent de `juste` à `partiel`.

• **Cache LLM attendu pour `fusion-2` (H3) :** le repli `restore-keys: llm-${{ runner.os }}-` restaurera le cache `llm-Linux-dcd38ee3…-49628970257` pour relire 30 `planifier` et 30 premiers `evaluer`.



## 3. Points en suspens

• **Prochaine étape M5e3 :** run `agent-run.yml` avec `politique=fusion-2` sur `data/questions-m3.json`, lancé par Opus après accord de Mathis (puis présentation des 3 résultats : `evaluer-m5`, `fusion`, `fusion-2`).

• **M6a en attente :** `.agent-work/TICKET-M6a-en-attente.md`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
