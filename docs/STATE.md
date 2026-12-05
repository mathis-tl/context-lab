# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Architecture, clôture M3a : juge retenu). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute seulement le workflow manuel `judge-probe.yml` (nécessaire au déclenchement manuel depuis une branche).

• **M3 (Évals et juge calibré) : en cours sur `m3-evals`** (poussée, non fusionnée). `bash .claude/check.sh` vert : `257 passed, 4 skipped`. `.venv` : 73 Mo.

• **M3a (sonde du juge) : terminé. Juge retenu : `gemma-4-26b-a4b-it`**, raisonnement coupé (`thinkingLevel: "minimal"`), 8 réessais à 1 s, 25 requêtes/min, prompt `v0-min`. Run `47538475116` (05/12) sur les 40 réponses M2 figées (`data/eval/m2-answers.jsonl`) :
  - 39 questions notées sur 40 en 1 lancement, JSON lisible 39 sur 39, 0 token de raisonnement facturé ;
  - 1,6 s médian par réponse réussie ; 44 tentatives sur 84 en 503 (absorbées par les réessais) ; environ 10 600 tokens, 0 $ ;
  - notes du juge (non calibrées) : 32 juste, 6 partiel, 1 faux (q24, vraie erreur de l'agent repérée à la main le 04/12) ;
  - 1 échec : q03, statut 0 (délai HTTP de 60 s), que le client ne réessaie pas.

• **Écartés :** `gemma-4-31b-it` (12 questions sur 40 en 2 lancements) et les replis gratuits hors Gemini (voir `docs/PISTES_ABANDONNEES.md`). La réserve xAI reste le repli.

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 35 questions sur 40 dont les chunks contiennent les ancres nécessaires.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8, dont le juge du 04–05/12), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais, budget, reprise, clés optionnelles `thinking_level` et `retry_backoffs` du client).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a et M3a2 clos (sonde du juge, contrat CLI, sorties, résultats des 3 runs).



## 3. Prochaine étape (option (a) choisie par Mathis le 05/12, nouvelle session)

**1.** **Ticket court :** rendre le statut 0 (erreur réseau ou délai de 60 s) réessayable dans `agent/llm.py`, comme un 503, avec test.

**2.** **Calibration du juge :** préparer un fichier où Mathis note à l'aveugle les 40 réponses M2 (juste / partiel / faux), puis mesurer l'accord juge / Mathis et ajuster le prompt du juge si besoin.

**3.** **Ensuite :** environ 30 questions multi-étapes avec distracteurs plantés, et environ 10 notes humaines de plus pour atteindre environ 50.

**4.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**5.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
