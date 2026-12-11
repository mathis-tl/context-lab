# Spécification M2 — Agent LangGraph avec trace complète

Statut : accepté dans GitHub Actions le 04/12 (`check.sh` vert : `242 passed, 4 skipped`). Runs : A `47180554583` (3 questions, 9 appels, JSON lisible 9/9) ; complet `47364954082` (22/40 questions, 77 appels, arrêt propre code 3) ; reprise `47367871608` (40/40, 62 appels réels, code 0) ; H5 `47379710580` (relance sans changement : 0 appel réel, 130 réponses servies par le cache, 40/40 questions, code 0).

## 1. Configuration (`agent/config.py`)

- `AGENT_LLM` : fournisseur `gemini`, modèle `gemini-3.5-flash-lite` (`AGENT_MODEL_REPLI = "gemini-3.1-flash-lite"` en repli manuel), `rpm=15`, `rpd=500` (quotas 3.5 non vérifiés), `temperature=0.0`, `max_output_tokens=1024`. Changer de modèle = modifier une ligne.
- `LLM_RETRY_BACKOFFS = (5.0, 10.0, 20.0, 40.0)` (au plus 4 réessais, soit 5 tentatives) ; `MAX_RETRY_WAIT_S = 120.0` (plafond absolu d'une attente avant réessai en secondes) ; `MAX_NETWORK_RETRIES = 2` (au plus 2 réessais sur erreur réseau ou délai statut `0`, un délai coûtant jusqu'à 60 s).
- Paramètres par défaut M2 : `AGENT_VARIANT = "fixed-1600"`, `AGENT_K = 5`, `MAX_TOURS = 2`, `MAX_CALLS_PER_QUESTION = 5`, `ESTIMATED_TOKENS_PER_CALL = 3500`, `DEFAULT_DEADLINE_SECONDS = 780.0`, `DEFAULT_MAX_CALLS = 200`, `POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5")`, `SEUIL_PERT_EVALUER = 0.08`.

## 2. Client LLM, cache et budget (`agent/llm.py`)

- Réutilise `attente_retry_after`, `extract_tokens`, `check_budget` et `transport_gemini` de `lab/quota_probe.py` (`transport_gemini` lit désormais le corps d'erreur HTTP en UTF-8, masque la clé par `***` et tronque à 300 caractères).
- Gestion des erreurs HTTP (`LLMCallError`) : réessais sur `{429, 500, 502, 503, 504}` et sur statut `0` (erreur réseau ou délai de 60 s, avec compteur réseau séparé borné à `MAX_NETWORK_RETRIES = 2`, soit 3 tentatives max, et sans ajouter `0` à `RETRY_HTTP_CODES` ; classe `"retry_epuise"` au 3e statut `0` ou si `attempt >= max_retries`). L'attente suit `Retry-After` numérique prioritaire, sinon `retry_backoffs` du client si présent ou `LLM_RETRY_BACKOFFS`, plafonnée à `MAX_RETRY_WAIT_S = 120.0` s, et lève `DeadlineReached` avant de dormir si `clock() + delay >= deadline`. Échec immédiat classe `"fatale"` sur `{400, 401, 403, 404}`, échec immédiat classe `"inconnue"` sur tout autre code HTTP.
- Clés optionnelles de configuration par client (`CachedLLMClient`, absentes d'`AGENT_LLM`) : `thinking_level` (str, injecte `generationConfig.thinkingConfig.thinkingLevel` et entre dans les `params` de la clé de cache via `build_llm_params`) ; `retry_backoffs` (tuple de float, remplace `LLM_RETRY_BACKOFFS` pour ce client en durées et en nombre de réessais). Sans ces clés, payload et empreintes de cache M2 restent inchangés.
- Chaque tentative compte dans `calls_made` ; `DeadlineReached`, `MaxCallsReached` et la pause RPM (`60 / rpm = 4,0 s`) sont vérifiés avant chaque tentative. Un échec n'écrit rien dans le cache.
- Cache `.cache/llm.json` indexé par SHA-256 de `[provider, model, params, prompt]`, écrit de façon atomique (`mkstemp` + `os.fsync` + `os.replace`) après chaque appel réussi.
- Budget affiché avant exécution (`calls`, `estimated_tokens`, `max_calls`) et refus (code `2`) si `planned_calls > max_calls`.
- Clé lue depuis `GEMINI_API_KEY`, jamais affichée ni écrite sur disque. `FakeLLM` permet les tests locaux sans réseau.

## 3. Format de trace (`agent/trace.py`)

- Un fichier `traces/<qid>-<n>.json` par appel LLM (réel, caché ou en échec `LLMCallError`) :
  - `qid`, `node`, `prompt`, `segments`, `response`, `usage` (`{prompt_tokens, output_tokens, total}` ou `null` si cache/échec), `from_cache`, `parse_error`, `sources_invalides`, et `error` (`{status, essais, classe, corps}`) si `LLMCallError`.
- Chaque segment suit `{id, type, source, text, n_tokens_est}` avec `type` dans `("system", "question", "chunk", "tool_output", "history")` (pas de `memory` en M2) et `n_tokens_est = ceil(len(text) / 4)`.
- Invariant garanti : `"".join(s["text"] for s in segments) == prompt` caractère pour caractère.

## 4. Graphe LangGraph (`agent/graph.py`)

- État partagé `AgentState` : `qid`, `question`, `requete`, `chunks`, `outils`, `action`, `tool_page`, `assez`, `tours`, `reponse`, `sources`, `history`, `call_index`, `trace_ids`, `usage_total`, `distractor` (`dict | None`), `distracteur_traite` (`bool`), `distracteur_deja_recupere` (`bool`).
- Nœuds : `planifier` (LLM) → `recuperer` (`embed_queries` + `rag.store.search`, dédoublonnage par `id`, puis au premier passage uniquement si `distractor` est fourni : marque `distracteur_deja_recupere=True` s'il est déjà présent, sinon l'ajoute en fin de liste ; renvoie exactement `{"chunks": merged}` lorsque `distractor` est `None`) → `evaluer` (LLM) → (`repondre` si `assez` ou `tours >= MAX_TOURS`, sinon `outil` → `recuperer` → `evaluer`) → `repondre` (LLM).
- Option `politique` (`build_agent_graph(..., politique="aucune")`, `ValueError` si hors `POLITIQUES_CONTEXTE`) : avec `"aucune"`, graphe et prompts strictement inchangés. Avec `"evaluer-m5"` : (R1) après `recuperer`, si `tours >= max_tours`, route directement vers `repondre` sans 3e appel `evaluer` ; (R2) au 1er appel `evaluer` (`tours == 0`), `scores_question` + `filtre_pertinence(..., SEUIL_PERT_EVALUER)` filtrent les segments `chunk` du prompt `evaluer` (distracteur gardé, non-distracteurs avec `score - max >= -0.08`) sans modifier `state["chunks"]`.
- Entrée du graphe (`run_question(graph, qid, question, distractor=None)`) : paramètre optionnel `distractor` ; sans cet argument (ou à `None`), le contexte et les prompts restent strictement identiques au comportement M2.
- Outils : `lire_page` ajoute le texte de la page `page` en segment `tool_output` ; `chercher` remplace `requete`.
- Parseur JSON tolérant (`parse_json_tolerant`) : retire les clôtures ` ```json `, puis 1 nouvel essai en cas d'échec, puis repli (`planifier` : `requete = question` ; `evaluer` : `assez = True` ; `repondre` : `reponse = texte brut, sources = []`) avec `parse_error = True`.
- Validation des sources : toute source absente du contexte (`chunks` ou `page:<n>`) est retirée et consignée dans `sources_invalides`.

## 5. Exécution CLI et reprise (`agent/run.py` & `.github/workflows/agent-run.yml`)

- CLI : `--max-calls`, `--deadline-seconds`, `--variant`, `--questions`, `--limit`, `--out`, `--politique` (choix `POLITIQUES_CONTEXTE`, défaut `aucune`), `--fake`.
- Reprise : saute les `qid` déjà présents dans `answers.jsonl`, flush après chaque question, écrit `summary.json` (incluant `"politique"`). Si une question restante porte un champ `distractor`, exige `variant == "fixed-1600"` avant le plan de budget (`ValueError` sinon) et vérifie que chaque `chunk_id` existe dans `make_chunks` (`ValueError` sinon) ; pour ces questions uniquement, ajoute `"distractor_id"` et `"distracteur_deja_recupere"` dans `answers.jsonl` (les questions sans `distractor` gardent exactement leurs clés M2). Sur `LLMCallError`, n'écrit pas la question dans `answers.jsonl` (retentée à la reprise), l'enregistre dans `errors.jsonl` (`qid`, `status`, `essais`, `classe`, `corps`) et dans la trace. Code `0` si complet, `2` si budget refusé, `3` sur échéance/plafond ou fin avec au moins un échec, `4` sur erreur `fatale` (400/401/403/404) ou 3 échecs consécutifs.
- Workflow `agent-run.yml` : `workflow_dispatch` (entrées `max_calls`, `deadline_seconds`, `limit`, `require_zero_calls`, `real_tests`, `questions` choix fermé `data/questions.json` par défaut ou `data/questions-m3.json`, `politique` choix fermé `aucune` par défaut ou `evaluer-m5`), `timeout-minutes: 15`, caches `fastembed`, `vectors.json` et `llm.json` (`restore@v4` + `save@v4` `if: always()`), artefact `results/agent-run/` nommé `agent-run-results-m3-evaluer-m5` si `questions == 'data/questions-m3.json'` et `politique == 'evaluer-m5'`, `agent-run-results-m3` si `questions == 'data/questions-m3.json'` sinon `agent-run-results`. Lorsque `real_tests=true`, exécute `tests/test_real_agent.py -q -s` (run A) avec `REAL_LLM_TESTS=1` et publie le taux d'analyse JSON dans `$GITHUB_STEP_SUMMARY` sans lancer l'agent complet.
