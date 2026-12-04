# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-04 (fin de session Architecture, acceptation M2 dans Actions).



## 1. Ce qui s'est passé

• **Tickets M2-fix2 et M2-fix3** écrits par Opus, exécutés par `mains` (Gemini 4), relus et rejoués par Opus (`check.sh` vert), commités sur `m2-agent` (`14af712`, `5e5413b`). Branche partie de `main` + cherry-pick de `f92094b` (sans le déclencheur `push` de `6abb58e`).

• **PR #8 fusionnée** (`5c95320`) : `agent-run.yml` sur `main`, ce qui permet `gh workflow run agent-run.yml --ref m2-agent` sans branche jetable.

• **3 runs Actions, accord de Mathis pour chacun :** run A (9 appels, 3 questions, JSON 9/9), run complet (22/40, 77 appels, arrêt propre code 3), reprise (40/40, 62 appels réels + 71 servis par le cache, code 0). Aucun 503 sur `gemini-3.5-flash-lite` en 148 appels, `errors.jsonl` vide.



## 2. Découvertes

• **Écart appels comptés / traces :** 77 appels pour 71 traces au run complet, 62 pour 59 à la reprise. Explication probable : réessais réussis (chaque tentative est comptée). Non prouvé, car les traces n'enregistrent ni réessais ni durée.

• **`answers.jsonl` non restauré entre deux runs Actions :** la reprise rejoue les questions déjà faites, servies à 0 appel par le cache LLM. Le résultat est juste, mais le plan affiché surestime les appels (200 prévus au lieu d'environ 90).

• **Rythme observé :** environ 10 s par appel (13 min pour 77 appels), pour une pause imposée de 4 s. La latence n'est pas mesurée.

• **`tests/test_real_agent.py`** écrit ses traces en dossier temporaire (artefact vide au run A) et ses docstrings citent encore `gemini-3.1-flash-lite`.



## 3. Points en suspens

• **H5** (relance à 0 appel) non vérifiée. Commande dans `docs/STATE.md` §3.

• **PR `m2-agent` → `main`** non ouverte.

• **Quotas de `gemini-3.5-flash-lite`** non lus dans la console (15/min et 500/jour supposés).

• **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
