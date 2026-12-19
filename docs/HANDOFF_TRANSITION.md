# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-18 (M5e clos, Langfuse LF0 + LF1 terminés ; passage à la conception du site M6).



## 1. Ce qui s'est passé

• **M5e (PR #18, `36d5734`) :** politiques `fusion` et `fusion-2` ajoutées à l'agent ; résultats appariés notés par le juge. 3 résultats à égalité : `evaluer-m5` −14,0 %, `fusion` −43,7 % (4 baisses dues à 3 arrêts trop précoces au 1er `evaluer`), `fusion-2` −24,1 % (même note moyenne que la référence, 28/30 identiques).

• **Langfuse (PR #19 `c37b237`, PR #20 `2ea17f9`) :** groupe de dépendances `obs` (installé seulement dans Actions, `.venv` local inchangé à 75 Mo), sonde LF0, exporteur LF1. 150 traces publiques envoyées une seule fois (run `50300681723`), 0 appel LLM, 957 unités sur 50 000.



## 2. Découvertes

• **Caches Actions isolés par branche :** une comparaison appariée doit faire ses 2 runs sur la même branche (politique d'abord, puis référence).

• **Empreinte des appels en cache :** il faut `sha256(prompt + réponse)` et non le prompt seul (26 conflits de `output_tokens` entre runs avec le prompt seul).

• **Langfuse :** `set_trace_as_public()` suffit (vérifié en navigation privée) ; les dates affichées sont celles de l'export ; le coût affiché est théorique.



## 3. Points en suspens

• **Site M6 :** concept validé (spec M6 §2), D.A visuelle à fournir par Mathis avant tout ticket de mise en forme ; voir `docs/STATE.md` §3.

• **Captures Langfuse avant le 17/01/2027.**

• **Tâches manuelles :** voir `docs/STATE.md` §4.
