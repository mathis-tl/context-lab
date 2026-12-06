# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-06 (session Exécution M4c1 : juge d'ablation et workflow prêts en local).



## 1. Ce qui s'est passé

• **Implémentation M4c1 (0 appel réseau, non commité) :** `lab/ablation_judge.py`, `.github/workflows/ablation-judge.yml`, `tests/test_ablation_judge.py` (9 tests), `tests/test_workflow_ablation_judge.py` (7 tests), mise à jour de `docs/specs/spec-m4-ablations.md`, `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md`.

• **Réutilisation de `lab/judge_probe.py` :** `JUDGE_PROMPT_VERSION`, `build_judge_config`, `build_judge_prompt`, `parse_note`, `make_recording_send`, `_sanitize_text` importés sans modification de `lab/judge_probe.py`, `lab/ablation.py`, `agent/` ni `data/eval/m4-ablation-answers.jsonl`.

• **Vérifications :** `bash .claude/check.sh` vert (`342 passed, 4 skipped`), plan vérifié sur `data/eval/m4-ablation-answers.jsonl` avec `--max-calls 0` (`calls=314`).



## 2. Découvertes

• **Déduplication M4c1 :** les 345 couples `(qid, variante)` de `data/eval/m4-ablation-answers.jsonl` produisent 314 prompts juge distincts (`31` doublons servis depuis le cache au fil de l'exécution).

• **Plafond corrigé en revue :** `check_llm_budget` refuse si appels prévus > `max_calls` ; défaut du workflow passé de `200` à `314` (prompts distincts), test `test_workflow_ablation_judge_defaut_max_calls_couvre_les_prompts`. Séquence : 2 × `max_calls=314` (le 1er s'arrête à l'échéance de 660 s), puis contrôle à 0 appel.



• **Saturation du juge :** Passage 1 `47662723641` (06/12 après-midi) : 67 tentatives dont 47 en 503 et 6 sans réponse en 60 s, 16 couples notés sur 345 (bruit : 10 juste, 4 partiel, 2 faux), 2 en échec (`m08`, `m09` `rep-1`, réessais épuisés en 503), 327 restants, code `3` à l'échéance ; 14 notes en cache sur `m4-ablations`. Ne pas changer de juge (calibration liée à `gemma-4-26b-a4b-it`).



## 3. Points en suspens

• **Revue & fusion PR M4c1 :** vérifier `git diff` sur `m4-ablations`, commiter (incluant `data/eval/m4-ablation-answers.jsonl` si validé), fusionner vers `main` puis déclencher `ablation-judge.yml` dans Actions sur accord de Mathis.

• **M4c2 (après notations) :** calcul de l'importance par chunk vs bruit de répétition et taux de validation des distracteurs.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
