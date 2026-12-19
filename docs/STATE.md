# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-18 (Langfuse LF0 + LF1 terminés : 150 traces publiques exportées ; prochaine étape : conception du site M6 avec Mathis). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`2ea17f9`, PR #20) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`), M4a+M4b (PR #13, `8ebcc7d`), M4c1 (PR #14, `03f1d4f`), M4c2 (PR #15, `0395504`), M5a + sonde M5b1 (PR #16, `65a141f`) M5b2 + M5c + M5d (PR #17, `1dd3fc5`), M5e (PR #18, `36d5734`), sonde Langfuse LF0 (PR #19, `c37b237`) et exporteur LF1 (PR #20, `2ea17f9`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **Jalon courant : M6 (Observabilité & Site). Langfuse terminé :** sonde LF0 (run `50293678494`) puis export LF1 (à blanc `50300512918`, envoi unique `50300681723`) : 150 traces publiques (5 runs appariés × 30 questions) dans Langfuse Cloud EU, avec appels, tokens, note du juge et étiquettes par politique (spec M6 §1). **M5 clos sur 3 résultats présentés à égalité** (décision de Mathis du 16/12) : `evaluer-m5` −14,0 % (28/30 notes identiques), `fusion` −43,7 % (25/30), `fusion-2` −24,1 % (28/30, même note moyenne que la référence).

• **Résultat apparié M5d (référence avant M5e) :** `evaluer-m5` = `−14,0 %` de tokens de prompt vs `aucune` (runs `48514512376` vs `48791250354`), 28/30 notes du juge identiques (juges `48781563816` et `48801775474`, `data/eval/judge-m5d-notes.jsonl` et `judge-m5d-ref-notes.jsonl`).

• **M4 (Ablations) terminé et versionné :** 345 variantes (`data/eval/m4-ablation-answers.jsonl`), 345 notes (`data/eval/m4-ablation-notes.jsonl`), importance par chunk (`data/eval/m4-chunk-importance.json`) : 25 questions stables sur 30, 187 retraits stables → **38 utiles** (`15 141` tokens), **144 neutres** (`57 461` tokens), **5 gênants** (`2 049` tokens) ; bruit de répétition mesuré en M4b.

• **Juge retenu :** `gemma-4-26b-a4b-it`, raisonnement `minimal`, prompt `v0-min` figé, 25 requêtes/min. Calibration : M2 (39 communes) accord `0,949`, kappa `0,809` ; M3 (10 douteux) accord `0,900`, kappa `0,808`.

• **Jeux d'évaluation figés :** 40 questions simples M2 (`data/questions.json`) ; 30 questions multi-étapes M3 dont 11 enchaînées et 15 distracteurs plantés (`data/questions-m3.json`, `judge-m3-notes.jsonl` : 18 `juste`, 7 `partiel`, 5 `faux`).

• **Écartés :** `gemma-4-31b-it`, replis gratuits hors Gemini, barème `v1` (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).



## 2. Spécifications vivantes (`docs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, politiques `evaluer-m5`, `fusion` et `fusion-2`, champ `repondu`, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a à M3d3b et clôture M3.

**5.** **[docs/specs/spec-m4-ablations.md](docs/specs/spec-m4-ablations.md)** : moteur d'ablation M4a, workflow M4b, juge M4c1, rapport M4c2.

**6.** **[docs/specs/spec-m5-politiques.md](docs/specs/spec-m5-politiques.md)** : politiques M5a–M5d3 et politiques `fusion` / `fusion-2` M5e (§11).

**7.** **[docs/specs/spec-m6-site.md](docs/specs/spec-m6-site.md)** : sonde Langfuse LF0 (§0), export Langfuse LF1 (§1) et site statique M6.



## 3. Prochaine étape

**1.** **Concept du site M6 validé le 19/12 (voir `docs/specs/spec-m6-site.md` §2) :** page unique en 6 écrans (promesse, graphique qualité/tokens, répartition des chunks, 3 fiches, grille de preuves 30×5 vers Langfuse, méthode et limites). D.A validée le 19/12 (spec §3 : néo-brutaliste type Langfuse, scroll par section, mascotte animée ; mascotte et nom du projet restent à choisir par Mathis). Ticket M6-D1 (brique données `data/site/results.json`) prêt dans `.agent-work/TICKET.md`, puis ticket maquette écran 1. L'ancien ticket M6a (`.agent-work/TICKET-M6a-en-attente.md`) ne connaît que `evaluer-m5` : à réécrire.

**2.** **Captures Langfuse avant le 17/01/2027** (l'offre gratuite n'affiche que 30 jours). Coût affiché par Langfuse = coût théorique au tarif payant.

**3.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**4.** **Avant de rendre le dépôt public :** relire les conditions Gemma. Renommer éventuellement le projet (à décider pendant la conception du site).



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
