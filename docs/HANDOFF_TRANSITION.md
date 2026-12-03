# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-03 (fin d'exécution ticket M2-fix2 sur `m2-agent`).



## 1. Ce qui s'est passé

• **Branche `m2-agent` créée depuis `main` (`ccd1c22`) avec cherry-pick `f92094b`** (conflits sur `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md` résolus en gardant `main`).

• **Ticket M2-fix2 exécuté (sans commit) :**
  - `lab/quota_probe.py::transport_gemini` lit le corps des `HTTPError` (UTF-8), masque toute occurrence de la clé par `***` et tronque à 300 caractères.
  - `agent/config.py` passe `AGENT_LLM["model"]` à `gemini-3.5-flash-lite`, ajoute `AGENT_MODEL_REPLI = "gemini-3.1-flash-lite"` et `LLM_RETRY_BACKOFFS = (5.0, 10.0, 20.0, 40.0)`.
  - `agent/llm.py` introduit `LLMCallError` (`retry_epuise`, `fatale`, `inconnue`), réessaie sur `{429, 500, 502, 503, 504}` (priorité `Retry-After` numérique), compte chaque tentative dans `calls_made` et vérifie `deadline`, `max_calls` et RPM avant chaque tentative.
  - `agent/trace.py`, `agent/graph.py` et `agent/run.py` tracent l'erreur, écrivent `errors.jsonl`, remettent à 0 le compteur d'échecs consécutifs sur succès, sortent en code `4` (erreur `fatale` ou 3 échecs d'affilée) ou `3` (fin avec au moins un échec), et laissent les questions en échec hors `answers.jsonl` pour reprise.

• **Vérification :** `bash .claude/check.sh` vert (`238 passed, 4 skipped`), les 13 tests nommés du ticket passent (`20 passed, 3 skipped, 219 deselected`), `.venv` = `73M`.



## 2. Points en suspens

• **Non commité sur `m2-agent` :** modifications M2-fix2 en attente de revue et commit par Opus.

• **Non vérifié :** comportement réel de `gemini-3.5-flash-lite` sur prompts longs de l'agent, quotas 3.5 dans la console AI Studio, taux de JSON lisible (H3), relance à 0 appel dans Actions (H5).
