# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Architecture : clôture M3).



## 1. Ce qui s'est passé

• **Notes humaines M3 :** Mathis a rempli `data/eval/calibration-m3.md` (10 cas douteux : 6 `juste`, 4 `partiel`).

• **Accord mesuré en local (sans API) :** `data/eval/accord-m3.json` : 10 réponses communes, accord brut `0,900`, kappa `0,808`, kappa linéaire `0,828` ; seul désaccord `m27` (humain `partiel`, juge `faux`). Commit `838451e`.

• **Décision de Mathis :** M3 clos avec le prompt `v0-min`, sans barème `v1` ; PR `m3-evals` → `main` ouverte.

• **Docs :** section « Clôture M3 » dans `docs/specs/spec-m3-evals.md`, ligne « barème `v1` » dans `docs/PISTES_ABANDONNEES.md`, `docs/STATE.md` réécrit.



## 2. Découvertes

• **Juge non trompé par le contexte incomplet :** les 6 réponses notées `juste` alors que les passages attendus manquaient sont aussi `juste` pour Mathis ; l'indicateur `contexte_couvre_ancres` ne peut pas remplacer le juge.

• **Sévérité constante :** 3 désaccords sur 49 notes communes M2 + M3 (`q15`, `q35`, `m27`), tous « juge plus sévère » : sans effet sur les comparaisons entre politiques, mais scores absolus légèrement sous-estimés (à dire sur le site M6).



## 3. Points en suspens

• **Fusion de la PR M3 :** en attente de l'accord visuel de Mathis (la PR touche deux workflows).

• **M4 :** démarrer par une session de recherche (sondes) sur les traces M2/M3 avant tout ticket.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
