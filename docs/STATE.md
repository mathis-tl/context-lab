# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Exécution M3b : statut 0 réessayable + fiche calibration). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute seulement le workflow manuel `judge-probe.yml` (nécessaire au déclenchement manuel depuis une branche).

• **M3 (Évals et juge calibré) : en cours sur `m3-evals`** (modifications locales M3b non commitées). `bash .claude/check.sh` vert : `265 passed, 4 skipped`. `.venv` : 73 Mo.

• **M3a (sonde du juge) : terminé. Juge retenu : `gemma-4-26b-a4b-it`**, raisonnement coupé (`thinkingLevel: "minimal"`), 8 réessais à 1 s, 25 requêtes/min, prompt `v0-min`. Run `47538475116` (05/12) sur les 40 réponses M2 figées (`data/eval/m2-answers.jsonl`) :
  - 39 questions notées sur 40, JSON lisible 39 sur 39, 0 token de raisonnement facturé, 1,6 s médian par 200, ~10 600 tokens, 0 $ ;
  - notes du juge (non calibrées) : 32 juste, 6 partiel, 1 faux (q24) ; 1 échec q03 (statut 0, délai 60 s).

• **M3b (statut 0 réessayable + fiche à l'aveugle) : implémenté et vérifié localement.**
  - `agent/config.py` (`MAX_NETWORK_RETRIES = 2`) et `agent/llm.py` : statut `0` réessayé au plus 2 fois avec compteur séparé et même garde `DeadlineReached` (`retry_epuise` au 3e statut `0`).
  - `lab/calibration.py` : `build_sheet`, `parse_sheet`, CLI `--write` (refus code `1` si existant). Fiche générée : `data/eval/calibration-m2.md` (40 sections `## q01` à `## q40`).

• **Écartés :** `gemma-4-31b-it` et replis gratuits hors Gemini (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 35 questions sur 40 dont les chunks contiennent les ancres nécessaires.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9, dont statut 0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais 429/5xx et statut 0, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a/M3a2 clos et M3b (fiche de calibration humaine à l'aveugle).



## 3. Prochaine étape

**1.** **Revue et commit M3b (Opus) :** relire le diff sur `m3-evals` et versionner le code, les tests, les docs et `data/eval/calibration-m2.md`.

**2.** **Notation humaine par Mathis :** remplir les 40 lignes `Note : ` dans `data/eval/calibration-m2.md` (à l'aveugle).

**3.** **Calibration du juge (M3c) :** relire les notes via `parse_sheet`, mesurer l'accord juge / Mathis (et relancer éventuellement la sonde pour q03), ajuster le prompt du juge si besoin.

**4.** **Ensuite :** environ 30 questions multi-étapes avec distracteurs plantés, et environ 10 notes humaines de plus (~50 au total).

**5.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**6.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
