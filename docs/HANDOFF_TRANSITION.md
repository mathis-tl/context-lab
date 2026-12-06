# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-07 (M4c2 : calcul local d'importance par chunk et distracteurs).



## 1. Ce qui s'est passé

• **Nouveaux fichiers M4c2 (0 appel API, non committés) :** `lab/ablation_report.py`, `tests/test_ablation_report.py` (7 tests), `data/eval/m4-chunk-importance.json` (`53 316` octets).

• **Documentation mise à jour sur place :** `docs/specs/spec-m4-ablations.md` (résultats M4c1 et section M4c2), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.



## 2. Découvertes

• **Importance par chunk (25 questions stables sur 30, 187 retraits) :** `38` utiles (`15 141` tokens), `144` neutres (`57 461` tokens), `5` gênants (`2 049` tokens) ; 77 % des retraits stables sont neutres et 20 % utiles.

• **Bruit et distracteurs :** taux de changement aléatoire estimé `(5 hausses stables + 1 baisse distracteur stable) / 187 = 0,0321` (`3,21 %`). Sur 15 distracteurs plantés : `12` neutres stables, `1` baisse stable, `2` instables égaux.

• **Groupes sur stables :** retirer tous les chunks (`sans-chunks`) fait baisser `16/25` questions ; retirer l'historique (`sans-historique`) `1/25`.



## 3. Points en suspens

• **Revue et PR `m4-ablations` → `main` :** vérifier `git diff` et fusionner M4c2 avant de démarrer M5 (politiques de contexte).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
