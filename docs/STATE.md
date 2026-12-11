# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-11 (M5 clos : comparaison appariée `evaluer-m5` / `aucune`, −14,0 % de tokens, 28/30 notes identiques). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`65a141f`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`), M4a+M4b (PR #13, `8ebcc7d`), M4c1 (PR #14, `03f1d4f`), M4c2 (PR #15, `0395504`) et M5a + sonde M5b1 (PR #16, `65a141f`) fusionnés ; PR #12 : règles de style de la session Architecture. Branches poussées sans PR, empilées : `m5b-pertinence` (M5b2) → `m5c-evaluer` (M5c1, M5c2, cours) → `m5d-validation` (M5d1).

• **Jalon courant : M5 clos sur `m5d-validation` (résultat apparié : `−14,0 %` de tokens, 28/30 notes identiques, juges `48781563816` et `48801775474`, notes `data/eval/judge-m5d-notes.jsonl` et `judge-m5d-ref-notes.jsonl`).** Snapshot `data/eval/m5d-ref-answers.jsonl` figé depuis le run de référence `agent-run.yml` `48791250354` (`politique=aucune`, 30/30 questions) et choix `jeu=m5d-ref` ajouté à `.github/workflows/judge-probe.yml` (tests dans `tests/test_workflow_judge_probe.py`). M5d2 validé : snapshot `data/eval/m5d-answers.jsonl` depuis `48514512376` (`evaluer-m5`, 30/30 questions, 112 appels, `234 699` tokens de prompt vs `276 521` en M3) et juge `48781563816` (`jeu=m5d`, 30/30 notées). M5d1 (`evaluer-m5` dans `agent/`) validé : sonde `relevance-probe.yml` `48391824821` verte (scores de l'agent = M5b1 à `1e-6`), run `48514512376` à `−15,1 %` de tokens de prompt (bruit de `planifier` inclus : requête différente de M3 pour 23/30 questions, voir spec M5 §10). M5c1+M5c2 terminés (`31aff27`, `376/376` décisions `evaluer` et `data/eval/m5-evaluer-policies.json`). M5b2 mesuré dans Actions (`643a57d`, `d86e657`, 25 questions stables) : `pert-08` 6/6 baisses (`2 403` tokens, `−23 %`, note `1,24`), `pert-05` 9/9 baisses (`1 796` tokens, `−42 %`, note `1,06`). M5b1 (`48013732960`, `9e6a015`) et M5a (`180/180`) terminés.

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

**6.** **[docs/specs/spec-m5-politiques.md](docs/specs/spec-m5-politiques.md)** : politiques `top-3`, `top-5`, `oracle`, résultats M5a, sonde similarité M5b1 (`lab/relevance_probe.py`), élagage pertinence M5b2, politiques `evaluer` M5c1-M5c2 et implémentation agent M5d1.



## 3. Prochaine étape

**1.** **M5 terminé (résultat apparié, spec M5 §10) :** `evaluer-m5` = `−14,0 %` de tokens de prompt (run `48514512376` contre référence `48791250354`), 28/30 notes du juge identiques (`48781563816`, `48801775474`), 2 baisses dont 1 causée par la politique (`m25`). Cours NotebookLM complété (chapitres 9.7, 9.8, 10). Prochaine étape : PR de la pile `m5b-pertinence` → `m5c-evaluer` → `m5d-validation` vers `main`, puis M6 (site).

**2.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
