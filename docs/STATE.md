# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-19 (M6-F) : `m6-fil-conducteur` : 7 correctifs d'audit pré-production hors Vercel (meta/favicon SVG carré, `overflow-x: clip` sans casser scroll-snap, mobile ≤ 760/600/520 px, garde `dialog[open]` + `getBoundingClientRect`, mascotte coins carrés, libellés Base 1/2, geste tactile) ; 489 tests verts ; `SW=1366` et `SW=500`, hauteurs 626/718/631/629/510/569/639 px ; non commité, en attente de revue et d'étape Vercel.



## 1. Jalon & État actuel

• **`origin/main` (`2ea17f9`, PR #20) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`), M2 (PR #9, `6520b63`), M3 (PR #11, `ee31f16`), M4a+M4b (PR #13, `8ebcc7d`), M4c1 (PR #14, `03f1d4f`), M4c2 (PR #15, `0395504`), M5a + sonde M5b1 (PR #16, `65a141f`) M5b2 + M5c + M5d (PR #17, `1dd3fc5`), M5e (PR #18, `36d5734`), sonde Langfuse LF0 (PR #19, `c37b237`) et exporteur LF1 (PR #20, `2ea17f9`) fusionnés ; PR #12 : règles de style de la session Architecture.

• **Jalon courant : M6 (Observabilité & Site).** Langfuse terminé (150 traces publiques dans Langfuse Cloud EU, run `50300681723`). Brique données M6-D1/D1b prête (`lab/build_results.py`, `data/site/results.json` de 81 142 octets avec bloc `projet`, 12 tests verts). Maquette M6-M1/M2/M3 et M6-E2 (PR #24) fusionnés ; M6-E3c prêt sur `m6-ecran3` ; M6-S1 + M6-E1b prêts sur `m6-squelette` (écran 1 « Le projet » avec texte technique / bouton `T` non-tech + cadre « Schéma animé du projet », écran 2 « Résultats » en 2 colonnes à 900 px, 28 tests verts dans `tests/test_site.py`).

• **M5 clos sur 3 résultats présentés à égalité** (décision de Mathis du 16/12) : `evaluer-m5` −14,0 % (28/30 notes identiques), `fusion` −43,7 % (25/30), `fusion-2` −24,1 % (28/30, même note moyenne que la référence).

• **M4 (Ablations) terminé et versionné :** 345 variantes, 345 notes, 25 questions stables sur 30, 187 retraits stables → **38 utiles** (`15 141` tokens), **144 neutres** (`57 461` tokens), **5 gênants** (`2 049` tokens) ; bruit de répétition mesuré en M4b.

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

**7.** **[docs/specs/spec-m6-site.md](docs/specs/spec-m6-site.md)** : sonde Langfuse LF0 (§0), export Langfuse LF1 (§1), concept et D.A (§2-§3), données `results.json` (§4), maquette du site M6-M1 (§5).



## 3. Prochaine étape

**1.** **Revue visuelle M6-E3c par Mathis (`cd site && npm run dev`) :** vérifier la lisibilité des deux barres à même échelle (187 retraits complets en haut, 43 blocs sur 23,0 % en bas), l'animation au clic / touche `N`, l'absence de défilement interne à 1440 x 900 et le rendu à 390 px, puis fusionner `m6-ecran3`.

**2.** **Écrans 4 à 6 et workflow de build :** tickets suivants par écran ou paire d'écrans (spec §2-§3), plus décision sur le build Astro dans Actions.

**3.** **Captures Langfuse avant le 17/01/2027** (l'offre gratuite n'affiche que 30 jours). Coût affiché par Langfuse = coût théorique au tarif payant.

**4.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**5.** **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).