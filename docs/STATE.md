# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Exécution M3c : mesure outillée de l'accord juge / Mathis). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute seulement le workflow manuel `judge-probe.yml`.

• **M3 (Évals et juge calibré) : en cours sur `m3-evals`** (dernier commit `1f23cb9`, modifications locales M3c non commitées). `bash .claude/check.sh` vert : `271 passed, 4 skipped`. `.venv` : 73 Mo.

• **M3a (sonde du juge) : terminé. Juge retenu : `gemma-4-26b-a4b-it`**, raisonnement coupé (`thinkingLevel: "minimal"`), 8 réessais à 1 s, 25 requêtes/min, prompt `v0-min`. Run `47538475116` (05/12) sur les 40 réponses M2 : 39/40 notées, 1 échec `q03` (statut 0).

• **M3b (statut 0 réessayable + fiche à l'aveugle) : commité (`1f23cb9`).** `MAX_NETWORK_RETRIES = 2` dans `agent/config.py` / `agent/llm.py` ; `lab/calibration.py` + `data/eval/calibration-m2.md` (40 notes humaines complétées : 35 `juste`, 4 `partiel`, 1 `faux`).

• **M3c (accord juge / Mathis) : implémenté et vérifié localement.**
  - `lab/agreement.py` + `tests/test_agreement.py` (6 tests) + `data/eval/accord-m2.json`.
  - Sur 39 communes (`q03` exclue) : matrice `[[32, 2, 0], [0, 4, 0], [0, 0, 1]]`, accord brut `0,949`, kappa `0,809`, kappa linéaire `0,835` ; 2 désaccords (`q15`, `q35` : humain `juste`, juge `partiel`).
  - Décision : prompt `v0-min` figé ; biais de sévérité sur 2 cas ; barème explicite `v1` à tester plus tard sur des notes humaines nouvelles.

• **Écartés :** `gemma-4-31b-it` et replis gratuits hors Gemini (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 35 questions sur 40 dont les chunks contiennent les ancres nécessaires.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9, dont statut 0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais 429/5xx et statut 0, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a/M3a2 clos, M3b et M3c (accord juge / Mathis).



## 3. Prochaine étape

**1.** **Revue et commit M3c (Opus) :** relire le diff sur `m3-evals` et versionner `lab/agreement.py`, `tests/test_agreement.py`, `data/eval/accord-m2.json` et les docs.

**2.** **Suite M3 :** environ 30 questions multi-étapes avec distracteurs plantés, et environ 10 notes humaines de plus (~50 au total) pour tester éventuellement le barème explicite `v1`.

**3.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**4.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
