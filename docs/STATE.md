# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-07 (M4c2 implémenté : rapport d'importance par chunk et distracteurs généré en local, 0 appel API). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`8ebcc7d`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`) et M4a+M4b (PR #13, `8ebcc7d`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **M4 (Ablations) : M4a, M4b, M4c1 et M4c2 exécutés sur `m4-ablations`.** Ablation de l'étape `repondre` seule : 345 variantes sur 345 (`data/eval/m4-ablation-answers.jsonl`), notées 345/345 par le juge (`data/eval/m4-ablation-notes.jsonl`, contrôle `47716062743` à 0 appel). **M4c2 (`lab/ablation_report.py`, `data/eval/m4-chunk-importance.json`) :** 25 questions stables sur 30 (instables : `m01, m13, m18, m22, m23` ; 60 répétitions vs M3 : 5 baisses, 53 égales, 2 hausses) ; 187 retraits sur stables → **38 utiles** (`15 141` tokens), **144 neutres** (`57 461` tokens), **5 gênants** (`2 049` tokens) ; 225 retraits toutes questions → 62 baisses, 157 égales, 6 hausses (`47` `chunk_id` distincts) ; groupes stables : `sans-chunks` 16 baisses / 9 égales, `sans-historique` 1 baisse / 24 égales ; distracteurs (15) : 1 baisse stable, 12 égaux stables, 2 égaux instables ; bruit aléatoire estimé `6 / 187 = 0,0321`.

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



**5.** **[docs/specs/spec-m4-ablations.md](docs/specs/spec-m4-ablations.md)** : moteur d'ablation M4a, contextes figés M3, workflow M4b (`ablation-run.yml`), juge M4c1 (`ablation-judge.yml`), rapport d'importance M4c2 (`lab/ablation_report.py`).



## 3. Prochaine étape

**1.** **Revue M4c2 et fusion `m4-ablations` → `main`**, puis cadrage **M5** (politiques de contexte comparées sur la courbe qualité / tokens, à partir des 38 chunks utiles vs 144 neutres / 5 gênants).

**3.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**4.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
