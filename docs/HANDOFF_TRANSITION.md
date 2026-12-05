# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3b).



## 1. Ce qui s'est passé

• **Statut 0 réessayable (`agent/config.py`, `agent/llm.py`) :** ajout de `MAX_NETWORK_RETRIES = 2` (un délai HTTP coûte jusqu'à 60 s). `_call_real_with_retry` réessaie le statut `0` au plus 2 fois avec un compteur réseau séparé, sans ajouter `0` à `RETRY_HTTP_CODES`, en appliquant `_retry_delay` et la garde `DeadlineReached` (`LLMCallError(0, corps, essais, "retry_epuise")` au 3e statut `0`).

• **Fiche de calibration à l'aveugle (`lab/calibration.py`) :** `build_sheet`, `parse_sheet` (insensible à la casse/espaces, `ValueError` citant le `qid` si hors barème) et CLI `--write` (refus code `1` si le fichier existe).

• **Fichier généré et tests :** `data/eval/calibration-m2.md` (40 sections `## q01` à `## q40`) ; `tests/test_agent_llm.py` (+4 tests statut 0, `test_code_inconnu_pas_de_reessai` sur `[418]`) et `tests/test_calibration.py` (5 tests sur les 40 vraies questions/réponses).

• **Documentation mise à jour :** `docs/specs/spec-m2-agent.md`, `docs/specs/spec-m3-evals.md`, `docs/stack.md` §9, `docs/STATE.md`. Aucun commit effectué.



## 2. Découvertes

• **Zéro fuite d'indices dans le corpus M2 :** aucune des 40 questions, ancres, réponses attendues ou réponses M2 ne contient le mot « juge » ni les noms de champs techniques (`sources`, `n_appels`, `usage`, `trace_ids`, `contexte_couvre_ancres`), et aucune réponse M2 ne contient de saut de ligne.



## 3. Points en suspens

• **Revue & commit M3b (Opus) :** valider le diff sur `m3-evals` et commiter (code, tests, docs, `data/eval/calibration-m2.md`).

• **Notation humaine (Mathis) :** compléter les lignes `Note : ` dans `data/eval/calibration-m2.md` avant la mesure d'accord juge / humain.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3. **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
