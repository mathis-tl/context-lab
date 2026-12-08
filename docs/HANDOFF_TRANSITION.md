# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-08 (M5c1 figé en local sur `m5c-evaluer`, 0 appel LLM).



## 1. Ce qui s'est passé

• **M5b2 mesuré dans Actions (`643a57d`, `d86e657`) :** sur les 25 questions stables, baisses `rep-1 / rep-2` : `pert-08` `6/6` (`2 403` tokens de prompt moyens, `−23 %`, note moyenne `1,24`), `pert-05` `9/9` (`1 796`, `−42 %`, note `1,06`) ; aucune baisse sur les prompts identiques au complet.

• **M5c1 implémenté sur `m5c-evaluer` (non committé, 0 appel réseau) :**
  • `lab/ablation.py` : `freeze_contexts(..., node="repondre"|"evaluer")`, `_freeze_trace_segments`, `_parse_call_number` et option CLI `freeze --node`.
  • `data/eval/m3-evaluer-contexts.json` : 53 contextes `evaluer` figés (`variant`, `run`, `node="evaluer"`).
  • `tests/fixtures/m3-traces-mini/` : 5 traces réelles de `m09` (`m09-1` à `m09-5`).
  • `tests/test_ablation.py` : `test_freeze_evaluer_counts`, `test_evaluer_contexts_rebuild_sha`, `test_evaluer_contexts_decisions`.

• **Docs mis à jour sur place :** `docs/specs/spec-m5-politiques.md` (§8 M5b2 & M5c1), `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`, `docs/PISTES_ABANDONNEES.md`.



## 2. Découvertes

• **Répartition M3 (`47568637494`, 113 traces) :** `evaluer` = `62 %` des tokens de prompt (`53` appels, `170 665` tokens, `95 %` de chunks) contre `37 %` pour `repondre`.

• **Intégrité vérifiée :** 53/53 prompts `evaluer` reconstruits à l'identique (SHA-256), `366` segments `chunk`, répartition exacte `(rang_evaluer, decision_m3)`.



## 3. Points en suspens

• **Prochaine étape M5c :** revue du diff `m5c-evaluer`, puis M5c2 (rejeu et réduction des contextes `evaluer`).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
