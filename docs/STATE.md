# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-08 (M5b1 mesuré dans Actions + M5b2 élagage par pertinence implémenté en local, 0 appel LLM). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`0395504`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`), M4a+M4b (PR #13, `8ebcc7d`), M4c1 (PR #14, `03f1d4f`) et M4c2 (PR #15, `0395504`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **Jalon courant : M5b2 (sur `m5b-pertinence`, code local prêt, 0 appel LLM).** M5b1 exécuté dans Actions (`48013732960`, `30/30` ordres reproduits, scores versionnés en `9e6a015` dans `data/eval/m5-relevance-scores.json` ; AUC `utile>neutre` = `0,574` question, `0,637` relatif au meilleur chunk, `0,644` max requêtes vs `0,585` rang). M5b2 ajoute le niveau `pertinence` (`pert-05`, `pert-08`, `120` variantes sur M3) dans `lab/ablation.py`, `--politiques` dans `lab/policy_report.py` et l'option `pertinence` dans `.github/workflows/ablation-run.yml`. M5a terminé : `180/180` réponses et `180/180` notes ; aucune des 3 politiques (`top-3`, `top-5`, `oracle`) ne garde la qualité.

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

**6.** **[docs/specs/spec-m5-politiques.md](docs/specs/spec-m5-politiques.md)** : politiques `top-3`, `top-5`, `oracle`, résultats M5a, sonde similarité M5b1 (`lab/relevance_probe.py`), élagage par pertinence M5b2 et workflows.



## 3. Prochaine étape

**1.** **Revue M5b2, fusion PR `m5b-pertinence` → `main` et lancement Actions `ablation-run` (`niveaux: pertinence`, `120` appels)** puis `ablation-judge` sur accord de Mathis.

**2.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
