# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Exécution M3d3b : snapshot `judge-m3-notes.jsonl` + fiche humaine `calibration-m3.md` des 10 cas douteux, sans appel API). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute seulement le workflow manuel `judge-probe.yml`.

• **M3 (Évals et juge calibré) : en cours sur `m3-evals`** (dernier commit poussé `ff49870` : M3d2 + relecture des 15 distracteurs, tous `Inutile : oui`). `bash .claude/check.sh` vert. `.venv` : 73 Mo.

• **M3a (sonde du juge) : terminé. Juge retenu : `gemma-4-26b-a4b-it`**, raisonnement coupé (`thinkingLevel: "minimal"`), 8 réessais à 1 s, 25 requêtes/min, prompt `v0-min`. Run `47538475116` (05/12) sur les 40 réponses M2 : 39/40 notées, 1 échec `q03` (statut 0).

• **M3b (statut 0 réessayable + fiche à l'aveugle) : commité (`1f23cb9`).** `MAX_NETWORK_RETRIES = 2` dans `agent/config.py` / `agent/llm.py` ; `lab/calibration.py` + `data/eval/calibration-m2.md` (40 notes humaines complétées : 35 `juste`, 4 `partiel`, 1 `faux`).

• **M3c (accord juge / Mathis) : commité (`31003b7`, `6a82318`, `4ceb545`).** `lab/agreement.py` + `data/eval/accord-m2.json` : sur 39 communes (`q03` exclue), accord brut `0,949`, kappa `0,809`, kappa linéaire `0,835`, 2 désaccords (`q15`, `q35`). Prompt `v0-min` figé.

• **M3d1a + M3d1a-fix2 (questions multi-étapes + distracteurs plantés, données seules) :** `data/questions-m3.json` (30 questions `m01`–`m30`, 11 enchaînées, 15 distracteurs `fixed-1600` sur les ids pairs) et fiche `data/eval/distracteurs-m3.md` ; `rag/questions.py`, `rag/distractors.py`, `tests/test_questions_m3.py` (11 tests verts).

• **M3d1b (injection du distracteur dans l'agent, sans API) : implémenté et vérifié localement.**
  - `agent/graph.py` : `AgentState` et `run_question(..., distractor=None)` ; au premier `recuperer`, si `distractor` est fourni et absent des résultats, ajout en fin de liste, sinon `distracteur_deja_recupere=True` sans doublon ; `None` inchangé.
  - `agent/run.py` : garde `variant == "fixed-1600"` avant le plan de budget, vérification des `chunk_id` dans l'index, ajout de `distractor_id` et `distracteur_deja_recupere` dans `answers.jsonl` uniquement sur les questions avec distracteur.
  - 5 tests dédiés verts (`tests/test_agent_graph.py`, `tests/test_agent_run.py`) ; `bash .claude/check.sh` vert (`287 passed, 4 skipped`).

• **M3d2 (choix du fichier de questions dans `.github/workflows/agent-run.yml`) : poussé (`d4fdb14`) et run M3 `47568637494` terminé (05/12, 10 min 31 s).** Sur les 30 questions : 30 terminées, 113 appels réels, 0 erreur, 282 821 tokens ; 4 appels médians par question (max 5) ; les ancres nécessaires sont dans le contexte pour 16 questions sur 30 seulement (3 sur 11 enchaînées), contre 35 sur 40 en M2 ; distracteur déjà ramené par la recherche pour `m12` et `m18` ; aucun distracteur cité dans les sources. Artefact `agent-run-results-m3`.
  - Entrée `questions` (`choice`, défaut `data/questions.json`, option `data/questions-m3.json`) passée via `env.QUESTIONS`, artefact conditionnel `agent-run-results-m3`, résumé nommé avec le fichier ; `tests/test_workflows.py` (6 tests verts), `bash .claude/check.sh` vert (`293 passed, 4 skipped`).

• **M3d3a (snapshot M3 et choix du jeu dans `judge-probe`, sans lancement) : implémenté et vérifié localement.**
  - `data/eval/m3-answers.jsonl` : copie exacte des 30 réponses du run `47568637494` (sha256 `304c8b39...b962a7`, 18 212 octets).
  - `lab/judge_probe.py` : options CLI `--questions` / `--answers`, validation des réponses manquantes avant budget (`ValueError`), champ `"questions"` dans `summary.json`, prompt `v0-min` et défauts M2 inchangés.
  - `.github/workflows/judge-probe.yml` : entrée `jeu` (`m2` / `m3`, défaut `m2`) via `env.QUESTIONS` et `env.ANSWERS`, titre de résumé avec `JEU`, artefact `judge-probe-m3-<model>`, caches et secrets inchangés. Tests dédiés verts (`tests/test_judge_probe.py`, `tests/test_workflow_judge_probe.py`).

• **M3d3b (snapshot notes M3 et fiche humaine 10 cas douteux, sans appel API) : implémenté et vérifié localement.**
  - `data/eval/judge-m3-notes.jsonl` : copie exacte du run `47571741110` (`42` tentatives dont `12` erreurs `503` réessayées, `10 853` tokens, `30/30` notées : `18` `juste`, `7` `partiel`, `5` `faux`, sha256 `c3b30593...ac7b22`).
  - `lab/calibration.py` : `titre="M2"` dans `build_sheet`, `qids` et `titre` dans `write_sheet` + CLI (`--qids`, `--titre`), défauts M2 inchangés.
  - `data/eval/calibration-m3.md` : fiche aveugle de 10 cas douteux (`m03`, `m06`, `m07`, `m12`, `m15`, `m16`, `m23`, `m25`, `m27`, `m29`), sans fuite du juge.

• **Écartés :** `gemma-4-31b-it` et replis gratuits hors Gemini (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 35 questions sur 40 dont les chunks contiennent les ancres nécessaires.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9, dont statut 0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, distracteur optionnel, réessais, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a/M3a2 clos, M3b, M3c, M3d1a, M3d1b, M3d2 (run M3), M3d3a (sonde du juge M2/M3) et M3d3b (notes M3 figées + fiche 10 cas douteux).



## 3. Prochaine étape

**1.** **Notation humaine M3 puis accord :** Mathis remplit `data/eval/calibration-m3.md`, puis on lance `uv run python -m lab.agreement --sheet data/eval/calibration-m3.md --judge data/eval/judge-m3-notes.jsonl --out data/eval/accord-m3.json` (local, sans API).

**2.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Relire les 15 distracteurs dans `data/eval/distracteurs-m3.md` (`Inutile : oui` / `non`).

**2.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**3.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**4.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).

**5.** Remplir les 10 notes humaines dans `data/eval/calibration-m3.md` (`juste` / `partiel` / `faux`).
