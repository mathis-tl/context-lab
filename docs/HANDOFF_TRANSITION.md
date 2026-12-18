# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-18 (M5e5 clos en local sur `m5e-fusion`, 0 appel API).



## 1. Ce qui s'est passé

• **M5e1–M5e2 (`fusion`) :** politique `fusion` ajoutée (`evaluer` répond directement dès `assez`). Runs appariés `49625494974` (`fusion`, 154 202 tokens de prompt, −43,7 %) vs `49628970257` (`aucune`, 274 025 tokens) ; snapshots `m5e-answers.jsonl` et `m5e-ref-answers.jsonl` figés.

• **M5e3–M5e4 (`fusion-2`) :** notes `fusion` figées (`judge-m5e-notes.jsonl`, 25/30 identiques, 4 baisses / 1 hausse, moyenne 1,333 vs 1,400). Politique `fusion-2` (fusion au 2e `evaluer` uniquement) ajoutée et mesurée (`49840083262` : 208 083 tokens, −24,1 % vs `49628970257`) ; snapshot `m5e2-answers.jsonl` figé.

• **M5e5 (clôture M5) :** notes `fusion-2` (`49847272494`) copiées dans `data/eval/judge-m5e2-notes.jsonl` (sha256 `960b13f044d3ea35331f55ab7d7e521643a1d5496265330bef6e014008d7220c`), test `test_m5e2_notes_figees` ajouté dans `tests/test_workflow_judge_probe.py`, docs et cours mis à jour sur les 3 résultats à égalité.



## 2. Découvertes

• **Bilan des 3 politiques appariées (30 questions M3) :** `evaluer-m5` (−14,0 % tokens, 28/30 identiques, 2 baisses / 0 hausse, moyenne 1,333) ; `fusion` (−43,7 %, 25/30 identiques, 4 baisses / 1 hausse, moyenne 1,333) ; `fusion-2` (−24,1 %, 28/30 identiques, 1 baisse `m25` / 1 hausse `m07`, moyenne 1,400).

• **Lecture :** `fusion-2` garde la qualité, `fusion` montre le coût d'une réponse trop précoce au 1er `evaluer` (`m16`, `m19`, `m20` passent de `chercher` à `assez` et de `juste` à `partiel`), et `m25` baisse dans les 3 politiques (question la plus fragile du jeu).



## 3. Points en suspens

• **Prochaine étape :** PR `m5e-fusion` → `main`, puis conception du site M6 avec Mathis (aucun ticket M6 avant).

• **M6a en attente :** `.agent-work/TICKET-M6a-en-attente.md`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
