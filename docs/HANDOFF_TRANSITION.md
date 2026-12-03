# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-03 (exécution du ticket M2 en local).



## 1. Ce qui s'est passé

• **Dépendance ajoutée (`pyproject.toml`) :** `langgraph==1.2.24` (44 paquets installés sans `embed`). `.venv` passe de **32 Mo** à **73 Mo** (+41 Mo).

• **Implémentation M2 (`agent/`) :**
  - `agent/config.py` : config `AGENT_LLM` (`gemini-3.1-flash-lite`, `rpm=15`, `rpd=500`), constantes M2 (`fixed-1600`, `AGENT_K=5`, `MAX_TOURS=2`).
  - `agent/llm.py` : `CachedLLMClient` (cache `.cache/llm.json` atomique, pause >= 4,0 s entre appels réels, 0 s sur cache, `DeadlineReached`, `MaxCallsReached`, réutilisation de `lab/quota_probe.py`), `FakeLLM`.
  - `agent/trace.py` : traces `traces/<qid>-<n>.json`, segments typés (`system`, `question`, `chunk`, `tool_output`, `history`), invariant `concat(segments) == prompt`.
  - `agent/graph.py` : graphe LangGraph (`planifier` -> `recuperer` -> `evaluer` -> `outil`/`repondre`), parseur JSON tolérant avec 1 nouvel essai puis repli (`parse_error=True`), filtrage `sources_invalides`.
  - `agent/run.py` : CLI avec construction d'index, cache vecteurs, reprise sur `answers.jsonl`, `summary.json`, codes `0`/`2`/`3`.

• **Tests & CI :** `tests/test_agent_{llm,trace,graph,run}.py` (15 tests verts, incluant `test_segments_egaux_prompt_tous_chemins` sur 40 questions et 4 chemins), `tests/test_real_agent.py` (interrupteur `REAL_LLM_TESTS=1`), `.github/workflows/agent-run.yml` (entrée `real_tests` pour run A). `bash .claude/check.sh` vert (`218 passed, 4 skipped`).

• **Docs :** `docs/specs/spec-m2-agent.md` créée ; `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md` mis à jour.



## 2. Points en suspens

• **Acceptation Actions non lancée :** `tests/test_real_agent.py` et `agent-run.yml` doivent être lancés par Opus après accord de Mathis (aucun appel API ni commit fait ici).

• **Précision de `n_tokens_est` :** estimation `ceil(len/4)` conservée pour M2 ; décision sur le comptage exact renvoyée à M4.

• **Hygiène (Mathis) :** URL PDF IFAB dans `data/corpus/SOURCE.md`, révocation clé du 27/11, relance `quota-probe`, nettoyage des 5 anciennes branches.
