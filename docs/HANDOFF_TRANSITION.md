# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-11 (M5d3 implémenté en local sur `m5d-validation`, 0 appel API).



## 1. Ce qui s'est passé

• **Préparation du juge M5d3 (`m5d-validation`, non committé, 0 appel API) :**
  • `data/eval/m5d-ref-answers.jsonl` : copie octet pour octet de `.agent-work/m5d-ref-answers-48791250354.jsonl` (30 réponses du run de référence `48791250354`, `politique=aucune`, sha256 `1ced71efb2d1aebe31d111aebb04c9112920d90a083246f7979feb4c384525d7`).
  • `.github/workflows/judge-probe.yml` : ajout du choix `m5d-ref` à `inputs.jeu` et description complétée (`QUESTIONS`, `ANSWERS`, artefact `judge-probe-m5d-ref-<model>`, caches/secret/plafonds intacts).
  • `tests/test_workflow_judge_probe.py` : mise à jour de `test_workflow_judge_probe_entree_jeu` (`["m2", "m3", "m5d", "m5d-ref"]`), ajout de `test_m5d_ref_answers_fige`.
  • Docs mis à jour sur place : `docs/specs/spec-m3-evals.md`, `docs/specs/spec-m5-politiques.md` (§10 M5d3), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Plan du juge sur `m5d-ref-answers.jsonl` :** `calls=30`, `estimated_tokens=9025`, refus sans clé API (`0` appel envoyé).



## 3. Points en suspens

• **Prochaine étape M5d :** revue du diff M5d3 sur `m5d-validation`, puis lancement de `judge-probe.yml` (`jeu=m5d-ref`) sur accord de Mathis.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
