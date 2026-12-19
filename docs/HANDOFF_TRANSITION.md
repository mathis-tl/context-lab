# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-D1 terminé : brique données `data/site/results.json` générée et testée).



## 1. Ce qui s'est passé

• **M6-D1 (local, 0 appel API) :** création de `lab/build_results.py`, génération déterministe de `data/site/results.json` (80 560 octets) à partir des 5 artefacts M5, de `summary.json` (LF1) et de `data/eval/m4-chunk-importance.json`, avec 9 tests dans `tests/test_build_results.py`.

• **Langfuse (PR #19 `c37b237`, PR #20 `2ea17f9`) :** groupe `obs` isolé dans Actions, 150 traces publiques envoyées une seule fois (run `50300681723`), 957 unités sur 50 000.



## 2. Découvertes

• **`results.json` :** 79 Ko (80 560 octets, sous le plafond de 150 Ko), aucune date ni horodatage, 150 URL publiques Langfuse vérifiées et 187 retraits stables M4.

• **Empreinte des appels en cache :** `sha256(prompt + réponse)` requis (26 conflits de `output_tokens` avec le prompt seul).



## 3. Points en suspens

• **Site M6 :** concept et D.A validés (`docs/specs/spec-m6-site.md` §2-§3), nom `ContextLab` retenu ; mascotte à choisir par Mathis avant la maquette écran 1.

• **Captures Langfuse avant le 17/01/2027** (fenêtre Hobby de 30 jours, coût affiché théorique).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
