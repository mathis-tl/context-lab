# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-11 (M5d2 implémenté en local sur `m5d-validation`, 0 appel API).



## 1. Ce qui s'est passé

• **Préparation du juge M5d (`m5d-validation`, non committé, 0 appel API) :**
  • `data/eval/m5d-answers.jsonl` : copie octet pour octet de `.agent-work/m5d-answers-48514512376.jsonl` (30 réponses du run `48514512376`, politique `evaluer-m5`, sha256 `b0390e5e35a8cd05374817f742c4fbe2920d67e95b281ae0d0bbaad996ad9029`).
  • `.github/workflows/judge-probe.yml` : ajout du choix `m5d` à `inputs.jeu`, généralisation de `QUESTIONS`/`ANSWERS` et nom d'artefact `judge-probe-m5d-<model>` (`m2` et `m3` inchangés, caches/secret/plafonds intacts).
  • `tests/test_workflow_judge_probe.py` : mise à jour de `test_workflow_judge_probe_entree_jeu` et `test_workflow_judge_probe_passe_jeu`, ajout de `test_workflow_judge_probe_artefact_m5d` et `test_m5d_answers_fige`.
  • Docs mis à jour sur place : `docs/specs/spec-m3-evals.md`, `docs/specs/spec-m5-politiques.md` (§10 M5d2), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Run M5d1 `48514512376` (`evaluer-m5`) :** 30/30 questions, 112 appels, `234 699` tokens de prompt (contre `276 521` pour le run M3 `47568637494`).



## 3. Points en suspens

• **Prochaine étape M5d :** revue du diff `m5d-validation`, puis lancement de `judge-probe.yml` (`jeu=m5d`) sur accord de Mathis.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
