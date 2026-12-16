# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-16 (M5e4 implémenté en local sur `m5e-fusion`, 0 appel API).



## 1. Ce qui s'est passé

• **Snapshot `fusion-2` figé (`data/eval/m5e2-answers.jsonl`) :** copie octet pour octet de l'artefact du run `49840083262` (`ead5e11063a1ba4e2d419194345808399f46f011ec7ff46983feeb268153ae04`, 30 lignes).

• **Workflow `judge-probe.yml` et tests (`tests/test_workflow_judge_probe.py`) :** choix `m5e2` ajouté après `m5e-ref` dans `inputs.jeu` ; `test_workflow_judge_probe_entree_jeu` mis à jour et `test_m5e2_answers_fige` ajouté.

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§11 M5e4), `docs/specs/spec-m3-evals.md` (choix `m5e2`), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Mesures appariées `fusion-2` (`49840083262` vs `49628970257`) :** 208 083 tokens de prompt vs 274 025 (−24,1 %), 30 `planifier` et 30 premiers `evaluer` relus du cache de référence (`from_cache`), 13 `planifier, evaluer, repondre`, 11 fusions au 2e `evaluer`, 6 `planifier, evaluer, evaluer, repondre`, 0 `repli_fusion` / `parse_error` / source invalide, 14/30 ancres couvertes vs 15/30 (perdue : `m25`), 13 réponses identiques (~17 nouveaux appels au juge).



## 3. Points en suspens

• **Prochaine étape M5e4 :** run du juge `judge-probe.yml` (`jeu=m5e2`) lancé par Opus après accord de Mathis.

• **M6a en attente :** `.agent-work/TICKET-M6a-en-attente.md`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
