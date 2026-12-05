# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3c).



## 1. Ce qui s'est passé

• **Mesure d'accord juge / humain (`lab/agreement.py`) :** réutilise `parse_sheet` et `VALID_NOTES` de `lab/calibration.py` ; implémente `load_judge_notes`, `align`, `confusion`, `cohen_kappa` (simple et pondéré `"linear"`, lève `ValueError` si `p_e == 1`), `disagreements` et le CLI `python -m lab.agreement`.

• **Rapport généré (`data/eval/accord-m2.json`) :** sur les 39 questions communes (`q03` exclue car `null` côté juge), matrice `[[32, 2, 0], [0, 4, 0], [0, 0, 1]]`, accord brut `0,949`, kappa `0,809`, kappa linéaire `0,835`, 2 désaccords (`q15` et `q35` : humain `juste`, juge `partiel`).

• **Tests et vérifications :** `tests/test_agreement.py` (6 tests) ajouté ; `bash .claude/check.sh` vert (`271 passed, 4 skipped`) ; `lab/judge_probe.py` (prompt `v0-min`) inchangé.

• **Documentation mise à jour :** `docs/specs/spec-m3-evals.md` (section M3c), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`. Aucun commit effectué.



## 2. Découvertes

• **Accord solide sur M2 (`kappa = 0,809`, `kappa_lineaire = 0,835`) :** les 2 seuls désaccords (`q15` omission non demandée, `q35` ajout exact) montrent un léger biais de sévérité du juge, sans désaccord extrême (`juste` ↔ `faux` = `0`).



## 3. Points en suspens

• **Revue & commit M3c (Opus) :** valider le diff sur `m3-evals` et versionner `lab/agreement.py`, `tests/test_agreement.py`, `data/eval/accord-m2.json` et les docs.

• **Suite M3 :** ~30 questions multi-étapes + distracteurs plantés et ~10 notes humaines nouvelles (~50 au total) pour tester plus tard un barème explicite `v1`.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3. **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
