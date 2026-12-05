# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3d3a).



## 1. Ce qui s'est passé

• **Snapshot M3 (`data/eval/m3-answers.jsonl`) :** copie octet pour octet de `.agent-work/m3-answers-47568637494.jsonl` (30 lignes, 18 212 octets, sha256 `304c8b39d2a2c4c073b658f3be68b2fdd98f575a5e26e5953d680e6e77b962a7`, aligné avec `data/questions-m3.json`).

• **Sonde du juge (`lab/judge_probe.py`) :** ajout de `--questions` et `--answers` dans `_parse_args` et `main` (défauts M2 inchangés), contrôle avant `print_budget_plan` des réponses manquantes (`ValueError` citant au plus 5 `id`), ajout de `"questions"` dans `summary.json`, docstrings mises à jour sans toucher au prompt `v0-min`.

• **Workflow (`.github/workflows/judge-probe.yml`) :** ajout de `workflow_dispatch.inputs.jeu` (`m2` / `m3`, défaut `m2`) passé par `env.QUESTIONS` et `env.ANSWERS`, titre du résumé incluant `JEU`, artefact `judge-probe-m3-<model>` sur `m3`, pas de cache et secret `GEMINI_API_KEY` inchangés.

• **Tests et docs :** 4 nouveaux tests dans `tests/test_judge_probe.py` et 5 dans `tests/test_workflow_judge_probe.py` ; mise à jour de `docs/specs/spec-m3-evals.md` (section M3d3a + constat run `47568637494` pour M4/M5), `docs/STATE.md` et ce handoff. Aucun appel API, aucun commit.



## 2. Découvertes

• **Constat traces run M3 `47568637494` (pistes M4/M5) :** `lire_page` jamais appelé sur 53 décisions « évaluer », 9 questions incomplètes arrêtées avec `assez: true`, 5 épuisant les 2 relances, couverture des ancres à 12/23 (enchaînées) et 31/38 (simples), 3/11 refus enchaînés et requête dupliquée sur `m24`.



## 3. Points en suspens

• **Revue risque haut & lancement M3d3a :** revue par Opus et Mathis du diff de `.github/workflows/judge-probe.yml` avant tout push, puis lancement manuel du workflow `judge-probe.yml` avec `jeu = m3` (30 appels prévus) sur décision de Mathis, suivi de M3d3b.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3. **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
