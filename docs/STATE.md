# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Architecture : accord juge / humain M3 mesuré, M3 clos, PR `m3-evals` → `main` ouverte). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute le workflow manuel `judge-probe.yml`.

• **M3 (Évals et juge calibré) : clos sur `m3-evals`, PR vers `main` ouverte (fusion en attente de l'accord visuel de Mathis : la PR touche `.github/workflows/agent-run.yml` et `judge-probe.yml`).** `bash .claude/check.sh` vert (`308 passed, 4 skipped`). `.venv` : 73 Mo.

• **Juge retenu :** `gemma-4-26b-a4b-it`, raisonnement `minimal`, prompt `v0-min` figé, 25 requêtes/min.

• **Calibration du juge (accord avec les notes de Mathis) :**
  - M2 (39 réponses communes) : accord brut `0,949`, kappa `0,809` (`data/eval/accord-m2.json`) ;
  - M3 (10 cas douteux choisis, non représentatifs) : accord brut `0,900`, kappa `0,808`, seul désaccord `m27` (`data/eval/accord-m3.json`) ;
  - cumul : 3 désaccords sur 49, tous « juge un cran plus sévère ». Barème `v1` écarté (voir `docs/PISTES_ABANDONNEES.md`).

• **Jeux d'évaluation figés :** 40 questions simples M2 (`data/questions.json`, réponses `data/eval/m2-answers.jsonl`, notes `judge-m2-notes.jsonl`) ; 30 questions multi-étapes M3 dont 11 enchaînées et 15 distracteurs plantés (`data/questions-m3.json`, `m3-answers.jsonl`, `judge-m3-notes.jsonl` : 18 `juste`, 7 `partiel`, 5 `faux`).

• **Constats M3 utiles pour M4/M5 :** les passages nécessaires sont dans le contexte pour 16 questions M3 sur 30 seulement (M2 : 35 sur 40) ; `lire_page` jamais demandé ; 9 questions déclarées « assez » trop tôt ; questions enchaînées notées `4 juste / 2 partiel / 5 faux` contre `14 / 5 / 0` pour les simples ; `contexte_couvre_ancres` sous-estime la qualité (6 réponses justes sans les passages attendus).

• **Écartés :** `gemma-4-31b-it`, replis gratuits hors Gemini, barème `v1` (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, distracteur optionnel, réessais, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a à M3d3b et section « Clôture M3 » (accord, décision).



## 3. Prochaine étape

**1.** **Fusion de la PR `m3-evals` → `main`** après accord visuel de Mathis sur les diffs de workflows.

**2.** **M4 — Ablations :** session Architecture de recherche (sondes) avant tout ticket : quelles parties du contexte retirer (chunks, plan, résultats d'outil, historique), mesure du bruit du juge (relance identique), budget dans Actions.

**3.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**4.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
