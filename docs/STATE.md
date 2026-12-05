# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-04 (session Exécution, M3a2 prêt sur `m3-evals`). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`6520b63`) :** à jour de la PR #9 (`m2-agent` → `main`). M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) sont terminés et fusionnés.

• **M3a2 (Juge Gemma 26B réglé) : implémenté sur `m3-evals` (en attente de revue et run Actions).** `CachedLLMClient` supporte `thinking_level` et `retry_backoffs` par client sans toucher `AGENT_LLM` ; `lab/judge_probe.py` passe en `thinking_level="minimal"`, `retry_backoffs=(1.0,) * 8`, `rpm=25`, `JUDGE_PROMPT_VERSION="v0-min"` ; `.github/workflows/judge-probe.yml` cible `[gemma-4-26b-a4b-it]` avec `max_calls=300` (`check.sh` : 257 passed, 4 skipped). Aucun appel API lancé en local.

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 40 réponses sur 40 avec source ; 35 sur 40 avec ancres couvertes dans les chunks. Justesse à évaluer en M3.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais, budget, reprise, `errors.jsonl`).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : sonde du juge M3a (contrat CLI, sorties `calls.jsonl` / `notes.jsonl` / `summary.json`, critère de décision).



## 3. Prochaine étape

**1.** **Revue et relance du workflow `judge-probe.yml` sur `gemma-4-26b-a4b-it`** (après accord de Mathis) puis vérification du critère M3a2 (≥ 30/40 au 1er run, ≥ 38/40 en ≤ 2 runs, ≥ 95 % JSON lisibles ; sinon bascule xAI).

**2.** **Ticket optionnel M2 (dette mineure) :** tracer les réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), la branche fusionnée `ci/agent-run-workflow`, et les autres branches anciennes (`git branch -a`).
