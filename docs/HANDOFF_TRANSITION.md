# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-04 (session Architecture, clôture M2).



## 1. Ce qui s'est passé

• **H5 vérifiée** (accord de Mathis) : run Actions `47379710580` sur `m2-agent`, `require_zero_calls=true`. Résultat : 0 appel LLM réel, 130 réponses servies par le cache restauré du run `47367871608`, 40 questions sur 40, code 0. Le cache indexé par empreinte tient sa promesse : une relance sans changement ne coûte rien.

• **Docs de clôture** sur `m2-agent` : `docs/STATE.md`, `docs/specs/spec-m2-agent.md` (statut accepté, 4 runs cités), `CLAUDE.md` (ligne M2 terminée).

• **PR `m2-agent` → `main`** ouverte puis fusionnée (numéro et commit annoncés à Mathis en fin de session). Fusion simulée avant : seul `CLAUDE.md` modifié des deux côtés, sur des lignes différentes, sans conflit.



## 2. Découvertes

• **Écart appels comptés / traces** (77 pour 71 au run complet) : toujours attribué aux réessais réussis, non prouvé (traces sans réessais ni durée). Couvert par le ticket optionnel de `docs/STATE.md` §3.

• **`answers.jsonl` non restauré entre deux runs Actions :** le plan d'appels affiché surestime (200 prévus pour environ 90 réels). Sans effet sur le résultat.



## 3. Points en suspens

• **M3** à ouvrir (sonde puis ticket).

• **Quotas de `gemini-3.5-flash-lite`** non lus dans la console (15/min et 500/jour supposés ; 139 appels consommés le 04/12).

• **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
