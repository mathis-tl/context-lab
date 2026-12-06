# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-06 (session Exécution M4c1 : module, workflow et tests du juge d'ablation prêts en local, 0 appel API). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`8ebcc7d`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`) et M4a+M4b (PR #13, `8ebcc7d`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **M4 (Ablations) : en cours sur `m4-ablations`.** Ablation de l'étape `repondre` seule, rejouée depuis son prompt figé (choix validés 05/12). M4a + M4b fusionnés (`8ebcc7d`) et exécutés : 345 variantes sur 345 en 347 appels agent réels, artefact `data/eval/m4-ablation-answers.jsonl` (345 lignes, 200 Ko, 1 `parse_error` : `m21` / `sans-chunk-fixed-1600-0034`). **M4c1 implémenté en local (0 appel API)** : `lab/ablation_judge.py` (déduplication 345 → 314 prompts distincts), `.github/workflows/ablation-judge.yml` et 16 tests locaux verts (`342 passed, 4 skipped` dans `.claude/check.sh`).

• **Bruit de répétition mesuré (M4b, niveau bruit) :** même prompt, même modèle, température 0 (payload identique, seule la clé de cache diffère) → texte identique pour 5 questions sur 30 seulement ; similarité de texte rep-1/rep-2 médiane 0,77 (min 0,07) ; sources identiques 21 sur 30. Sans chunks : 0 source citée pour 28 questions sur 30.

• **Sondes M4 (traces du run M3) :** chunks = 96 % des tokens du prompt `repondre` (3 117 tokens moyens) ; 8 chunks médians par question dont 2 portent une ancre (21 % des tokens de chunks) ; 15 distracteurs sur 15 présents dans ce contexte ; 30 prompts sur 30 reconstruits à l'identique depuis les `chunk_id`.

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



**5.** **[docs/specs/spec-m4-ablations.md](docs/specs/spec-m4-ablations.md)** : moteur d'ablation M4a, contextes figés M3, workflow manuel M4b (`ablation-run.yml`), juge d'ablation M4c (`ablation-judge.yml`).



## 3. Prochaine étape

**1.** **M4c1 : PR #14 fusionnée (`03f1d4f`), notation en cours.** Passage 1 `47662723641` (06/12 après-midi) : 67 tentatives dont 47 en 503 et 6 sans réponse en 60 s, 16 couples notés sur 345 (bruit : 10 juste, 4 partiel, 2 faux), 2 en échec (`m08`, `m09` `rep-1`, réessais épuisés en 503), 327 restants, code `3` à l'échéance ; 14 notes en cache sur `m4-ablations`. Suite : relancer dans la nuit (heure moins chargée) `gh workflow run ablation-judge.yml --ref m4-ablations -f max_calls=314` jusqu'à 345 notes, puis contrôle `require_zero_calls=true`, puis ticket M4c2 (importance par chunk vs bruit, distracteurs ; règle validée : référence = notes M3, rep-1, rep-2).

**3.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**4.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
