# Spécification M2 — Agent LangGraph avec trace complète

Statut : implémenté en local (`check.sh` vert : `218 passed, 4 skipped`), en attente d'acceptation dans GitHub Actions.

## 1. Configuration (`agent/config.py`)

- `AGENT_LLM` : fournisseur `gemini`, modèle `gemini-3.1-flash-lite`, `rpm=15`, `rpd=500`, `temperature=0.0`, `max_output_tokens=1024`. Changer de modèle = modifier une ligne.
- Paramètres par défaut M2 : `AGENT_VARIANT = "fixed-1600"`, `AGENT_K = 5`, `MAX_TOURS = 2`, `MAX_CALLS_PER_QUESTION = 5`, `ESTIMATED_TOKENS_PER_CALL = 3500`, `DEFAULT_DEADLINE_SECONDS = 780.0`, `DEFAULT_MAX_CALLS = 200`.

## 2. Client LLM, cache et budget (`agent/llm.py`)

- Réutilise `call_with_retry`, `extract_tokens`, `check_budget` et `transport_gemini` de `lab/quota_probe.py`.
- Cache `.cache/llm.json` indexé par SHA-256 de `[provider, model, params, prompt]`, écrit de façon atomique (`mkstemp` + `os.fsync` + `os.replace`) après chaque appel réel.
- Budget affiché avant exécution (`calls`, `estimated_tokens`, `max_calls`) et refus (code `2`) si `planned_calls > max_calls`.
- Rythme : pause minimale de `60 / rpm = 4,0 s` entre deux appels réels ; `0 s` pour un appel servi par le cache.
- Garde-fous en cours de run : `DeadlineReached` (de `rag/embeddings.py`) et `MaxCallsReached` arrêtent proprement avec code de sortie `3`.
- Clé lue depuis `GEMINI_API_KEY`, jamais affichée ni écrite sur disque. `FakeLLM` permet les tests locaux sans réseau.

## 3. Format de trace (`agent/trace.py`)

- Un fichier `traces/<qid>-<n>.json` par appel LLM (réel ou servi par le cache) :
  - `qid`, `node`, `prompt`, `segments`, `response`, `usage` (`{prompt_tokens, output_tokens, total}` ou `null` si cache), `from_cache`, `parse_error`, `sources_invalides`.
- Chaque segment suit `{id, type, source, text, n_tokens_est}` avec `type` dans `("system", "question", "chunk", "tool_output", "history")` (pas de `memory` en M2) et `n_tokens_est = ceil(len(text) / 4)`.
- Invariant garanti : `"".join(s["text"] for s in segments) == prompt` caractère pour caractère.

## 4. Graphe LangGraph (`agent/graph.py`)

- État partagé `AgentState` : `qid`, `question`, `requete`, `chunks`, `outils`, `action`, `tool_page`, `assez`, `tours`, `reponse`, `sources`, `history`, `call_index`, `trace_ids`, `usage_total`.
- Nœuds : `planifier` (LLM) → `recuperer` (`embed_queries` + `rag.store.search`, dédoublonnage par `id`) → `evaluer` (LLM) → (`repondre` si `assez` ou `tours >= MAX_TOURS`, sinon `outil` → `recuperer` → `evaluer`) → `repondre` (LLM).
- Outils : `lire_page` ajoute le texte de la page `page` en segment `tool_output` ; `chercher` remplace `requete`.
- Parseur JSON tolérant (`parse_json_tolerant`) : retire les clôtures ` ```json `, puis 1 nouvel essai en cas d'échec, puis repli (`planifier` : `requete = question` ; `evaluer` : `assez = True` ; `repondre` : `reponse = texte brut, sources = []`) avec `parse_error = True`.
- Validation des sources : toute source absente du contexte (`chunks` ou `page:<n>`) est retirée et consignée dans `sources_invalides`.

## 5. Exécution CLI et reprise (`agent/run.py` & `.github/workflows/agent-run.yml`)

- CLI : `--max-calls`, `--deadline-seconds`, `--variant`, `--questions`, `--limit`, `--out`, `--fake`.
- Reprise : saute les `qid` déjà présents dans `answers.jsonl`, flush après chaque question, écrit `summary.json`. Code `0` si complet, `2` si budget refusé, `3` sur échéance ou plafond.
- Workflow `agent-run.yml` : `workflow_dispatch` (entrées `max_calls`, `deadline_seconds`, `limit`, `require_zero_calls`, `real_tests`), `timeout-minutes: 15`, caches `fastembed`, `vectors.json` et `llm.json` (`restore@v4` + `save@v4` `if: always()`), artefact `results/agent-run/`. Lorsque `real_tests=true`, exécute `tests/test_real_agent.py -q -s` (run A) avec `REAL_LLM_TESTS=1` et publie le taux d'analyse JSON dans `$GITHUB_STEP_SUMMARY` sans lancer l'agent complet.
