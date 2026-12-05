# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3d1a-fix2).



## 1. Ce qui s'est passé

• **Corrections relues (`data/questions-m3.json`) :** script `.agent-work/fix2_questions.py` appliqué : réécritures `m02`, `m03`, `m07`, `m09`, `m14` ; `chained: false` et suppression d'`etapes` sur 6 questions (`m01`, `m12`, `m13`, `m14`, `m23`, `m25`) ; `distractor_exclude` sur 5 questions (`m04`, `m10`, `m12`, `m18`, `m28`) ; ancres `m05`, `m08`, `m24` ; formulations `m11`, `m18`, `m20`, `m27` — total **11 questions enchaînées** (`m02`, `m03`, `m07`, `m08`, `m09`, `m10`, `m15`, `m18`, `m24`, `m27`, `m29`) et 19 juxtaposées.

• **Seuil et validation (`rag/questions.py`, `tests/test_questions_m3.py`) :** `MIN_CHAINED_M3 = 11` (seuil 15 abandonné, décision Mathis 05/12) ; `test_questions_m3_enchainees` mis à jour (égalité exacte des 11 ids) et ajout de `test_distracteur_m12_sans_decompte_visuel`.

• **Distracteurs et vérifications :** 15 distracteurs recalculés et `data/eval/distracteurs-m3.md` régénérée (12 chunks distincts, score TF-IDF min `0,0659`, médian `0,1277`, max `0,206` ; `m12` → `fixed-1600-0035` sans « décompte visuel » ni « main levée »). `tests/test_questions_m3.py` : 11 tests verts ; `bash .claude/check.sh` vert. Aucun commit effectué.



## 2. Découvertes

• **Distracteur `m12` et seuils :** avec les exclusions étendues, `m12` pointe sur `fixed-1600-0035` (score `0,0824`), sans « décompte visuel » ni « main levée » ; le seuil d'enchaînement est aligné sur les 11 questions réellement enchaînées.



## 3. Points en suspens

• **Relecture humaine & commit M3d1a :** Opus valide M3d1a-fix2, Mathis relit `data/eval/distracteurs-m3.md` (`Inutile : oui/non`), puis Opus commite M3d1a sur `m3-evals`.

• **Suite M3d1b / M3d2 :** injection des distracteurs plantés dans l'agent, run Actions (mesure réelle des questions à ≥ 2 recherches) et ~10 notes humaines nouvelles (~50 au total) pour évaluer un barème `v1`.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3. **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
