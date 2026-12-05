# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3d3b).



## 1. Ce qui s'est passé

• **Snapshot des notes M3 (`data/eval/judge-m3-notes.jsonl`) :** copie octet pour octet de `.agent-work/judge-m3-notes-47571741110.jsonl` (run `47571741110`, 30 lignes, 13 874 octets, sha256 `c3b30593f182cc51e6ce4f4519be5a96daf5a74990833080e4846006baac7b22`, notes `18` `juste` / `7` `partiel` / `5` `faux`).

• **Outillage (`lab/calibration.py`) :** ajout de `titre="M2"` dans `build_sheet` et de `qids` / `titre` dans `write_sheet` et la CLI (`--qids`, `--titre`), avec contrôle `ValueError` sur `qid` inconnu ; sortie M2 par défaut inchangée octet pour octet.

• **Fiche M3 (`data/eval/calibration-m3.md`) :** générée à l'aveugle pour les 10 cas douteux (`m03`, `m06`, `m07`, `m12`, `m15`, `m16`, `m23`, `m25`, `m27`, `m29`), sans `contexte_couvre_ancres` ni justification du juge, avec champs `Note : ` vides.

• **Tests et docs :** 5 tests ajoutés dans `tests/test_calibration.py` et 1 dans `tests/test_agreement.py` ; mise à jour de `docs/specs/spec-m3-evals.md` (section M3d3b), `docs/STATE.md` et ce handoff. Aucun appel API, aucun commit.



## 2. Découvertes

• **Échantillon non représentatif :** la fiche `calibration-m3.md` cible uniquement 10 cas douteux (6 `juste` sans couverture, 1 `faux` avec couverture, 3 `partiel` avec couverture) ; l'accord mesuré dessus ne représentera pas tout le jeu M3.



## 3. Points en suspens

• **Prochaine étape (Mathis puis local sans API) :** Mathis remplit `data/eval/calibration-m3.md`, puis exécuter `uv run python -m lab.agreement --sheet data/eval/calibration-m3.md --judge data/eval/judge-m3-notes.jsonl --out data/eval/accord-m3.json`.

• **PR `m3-evals` → `main` & hygiène :** à ouvrir à la fin de M3 ; tâches manuelles restantes listées dans `docs/STATE.md` §4.
