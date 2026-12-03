# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-03 (fin d'exécution ticket M2-fix2 sur `m2-agent`). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`main` (dépôt `mathis-tl/context-lab`) :** à jour de `ccd1c22` (docs). M0 (`b7eb3f4`) et M1 (PR #4, `cc805f7`) sont terminés et fusionnés.

• **Branche `m2-agent` (M2 + M2-fix2 implémentés en local, non commités pour M2-fix2) :** basée sur `main` + cherry-pick `f92094b`, plus les corrections M2-fix2 : `transport_gemini` garde le corps d'erreur masqué/tronqué (300 car.), `CachedLLMClient` réessaie sur `{429, 500, 502, 503, 504}` (5/10/20/40 s ou `Retry-After`) avec comptage de chaque tentative, `run.py` journalise `errors.jsonl` + trace et sort en code `4` (erreur fatale ou 3 échecs d'affilée) ou `3` (fin avec échec/reprise), agent passé à `gemini-3.5-flash-lite` (`AGENT_MODEL_REPLI = "gemini-3.1-flash-lite"`).

• **Vérification locale :** `bash .claude/check.sh` vert (`238 passed, 4 skipped`), `.venv` = **73 Mo**.

• **Non mesuré à ce jour :** comportement de `gemini-3.5-flash-lite` sur prompts longs de l'agent, quotas réels de 3.5 dans la console AI Studio, taux de JSON lisible (H3), relance à 0 appel dans Actions (H5), run complet des 40 questions.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, agent `gemini-3.5-flash-lite` (quotas marqués non vérifiés), mesures du 03/12 (§8), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, retry, budget, reprise, `errors.jsonl`).



## 3. Prochaine étape

**1.** **Revue & commit (session Architecture Opus) :** relire `git diff` sur `m2-agent`, commiter M2-fix2.

**2.** **Acceptation Actions (accord de Mathis + lecture des quotas 3.5 en console) :** run A (`tests/test_real_agent.py`, 15 appels max), run complet (200 appels max), relance avec `require_zero_calls` (H5).

**3.** **M3 (Évals et juge calibré) :** après acceptation M2. **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` dans la console AI Studio avant le run A.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer en fin de M2 les branches jetables `m2-run-a` et `probe-35`.
