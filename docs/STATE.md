# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-07 (M5a2 : arrêt propre code 3 sur retry_epuise dans lab/ablation.py et suppression des replis silencieux de lab/policy_report.py, 0 appel API). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`0395504`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`), M4a+M4b (PR #13, `8ebcc7d`), M4c1 (PR #14, `03f1d4f`) et M4c2 (PR #15, `0395504`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **Jalon courant : M5a2 (sur `m5-politiques`, code local prêt, 0 appel lancé).** Politiques `top-3`, `top-5` et `oracle` implémentées dans `lab/ablation.py` (180 variantes sur 30 questions M3). Après les runs Actions `47839330612` (32/180 variantes, 37 appels, HTTP 503) et `47841156649` (0 nouvelle variante, 32 hits cache, 5 appels en 503), `run_ablation` sort en code `3` sur `LLMCallError(classe="retry_epuise")` et trace `arret` dans `summary.json`. `lab/policy_report.py` exige désormais les fichiers M4 sans repli silencieux.

• **M4 (Ablations) terminé et versionné :** 345 variantes (`data/eval/m4-ablation-answers.jsonl`), 345 notes (`data/eval/m4-ablation-notes.jsonl`), importance par chunk (`data/eval/m4-chunk-importance.json`) : 25 questions stables sur 30 (`m01, m13, m18, m22, m23` instables), 187 retraits stables → **38 utiles** (`15 141` tokens), **144 neutres** (`57 461` tokens), **5 gênants** (`2 049` tokens) ; distracteurs (15) : 1 baisse stable, 12 égaux stables, 2 égaux instables ; bruit aléatoire estimé `6 / 187 = 0,0321`.

• **Bruit de répétition mesuré (M4b, niveau bruit) :** même prompt, même modèle, température 0 → texte identique 5/30 ; similarité médiane 0,77 (min 0,07) ; sources identiques 21/30. Sans chunks : 0 source citée pour 28/30.

• **Sondes M4 (traces M3) :** chunks = 96 % des tokens du prompt `repondre` (3 117 tokens moyens) ; 8 chunks médians par question ; 15 distracteurs sur 15 présents dans ce contexte ; 30 prompts sur 30 reconstruits à l'identique depuis les `chunk_id`.

• **Juge retenu :** `gemma-4-26b-a4b-it`, raisonnement `minimal`, prompt `v0-min` figé, 25 requêtes/min. Calibration : M2 (39 communes) accord `0,949`, kappa `0,809` ; M3 (10 douteux) accord `0,900`, kappa `0,808`.

• **Jeux d'évaluation figés :** 40 questions simples M2 (`data/questions.json`) ; 30 questions multi-étapes M3 dont 11 enchaînées et 15 distracteurs plantés (`data/questions-m3.json`, `judge-m3-notes.jsonl` : 18 `juste`, 7 `partiel`, 5 `faux`).

• **Écartés :** `gemma-4-31b-it`, replis gratuits hors Gemini, barème `v1` (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).



## 2. Spécifications vivantes (`docs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, distracteur optionnel, réessais, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a à M3d3b et clôture M3.

**5.** **[docs/specs/spec-m4-ablations.md](docs/specs/spec-m4-ablations.md)** : moteur d'ablation M4a, workflow M4b, juge M4c1, rapport M4c2.

**6.** **[docs/specs/spec-m5-politiques.md](docs/specs/spec-m5-politiques.md)** : politiques `top-3`, `top-5`, `oracle`, rapport comparatif `lab/policy_report.py` et adaptations workflows.



## 3. Prochaine étape

**1.** **Revue M5a2 et fusion `m5-politiques` → `main`**, puis sur accord de Mathis : relance GitHub Actions `ablation-run` (`niveaux=politique`, reprise cache 32/180) et `ablation-judge` (≤ 180 appels), suivi de `python -m lab.policy_report`.

**2.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
