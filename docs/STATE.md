# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-05 (session Exécution M3d1a-fix2 : corrections relues appliquées, seuil d'enchaînement abaissé à 11 et distracteurs recalculés). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`origin/main` (`08c7d93`) :** M0 (`b7eb3f4`), M1 (PR #4, `cc805f7`) et M2 (PR #9, `6520b63`) terminés et fusionnés ; PR #10 ajoute seulement le workflow manuel `judge-probe.yml`.

• **M3 (Évals et juge calibré) : en cours sur `m3-evals`** (dernier commit `4ceb545`, modifications locales M3d1a + M3d1a-fix + M3d1a-fix2 non commitées). `bash .claude/check.sh` vert. `.venv` : 73 Mo.

• **M3a (sonde du juge) : terminé. Juge retenu : `gemma-4-26b-a4b-it`**, raisonnement coupé (`thinkingLevel: "minimal"`), 8 réessais à 1 s, 25 requêtes/min, prompt `v0-min`. Run `47538475116` (05/12) sur les 40 réponses M2 : 39/40 notées, 1 échec `q03` (statut 0).

• **M3b (statut 0 réessayable + fiche à l'aveugle) : commité (`1f23cb9`).** `MAX_NETWORK_RETRIES = 2` dans `agent/config.py` / `agent/llm.py` ; `lab/calibration.py` + `data/eval/calibration-m2.md` (40 notes humaines complétées : 35 `juste`, 4 `partiel`, 1 `faux`).

• **M3c (accord juge / Mathis) : commité (`31003b7`, `6a82318`, `4ceb545`).** `lab/agreement.py` + `data/eval/accord-m2.json` : sur 39 communes (`q03` exclue), accord brut `0,949`, kappa `0,809`, kappa linéaire `0,835`, 2 désaccords (`q15`, `q35`). Prompt `v0-min` figé.

• **M3d1a + M3d1a-fix2 (questions multi-étapes + distracteurs plantés, données seules) : corrigé et vérifié localement.**
  - `data/questions-m3.json` : 30 questions multi-étapes `m01`–`m30` (5 à 9 questions par zone), dont **11 enchaînées** (`m02`, `m03`, `m07`, `m08`, `m09`, `m10`, `m15`, `m18`, `m24`, `m27`, `m29`) et 19 juxtaposées ; réécritures/ancres/formulations appliquées ; `distractor_exclude` sur 5 questions (`m04`, `m10`, `m12`, `m18`, `m28`).
  - 15 distracteurs `fixed-1600` recalculés sur les ids pairs (12 chunks distincts, 3 à cheval sur ≥ 2 zones ; score TF-IDF min `0,0659`, médian `0,1277`, max `0,206` ; `m12` → `fixed-1600-0035`) et fiche `data/eval/distracteurs-m3.md` régénérée.
  - `rag/questions.py` (`MIN_CHAINED_M3 = 11`), `rag/distractors.py` (`pick_distractor` respecte `distractor_exclude`), `tests/test_questions_m3.py` (11 tests verts, dont `test_distracteur_m12_sans_decompte_visuel`).

• **Écartés :** `gemma-4-31b-it` et replis gratuits hors Gemini (voir `docs/PISTES_ABANDONNEES.md`). Réserve : xAI (5 $).

• **Mesures M2 de référence (40 questions, `gemini-3.5-flash-lite`) :** prompt médian 2 345 tokens (max 4 485) ; 3 appels LLM médians par question ; 35 questions sur 40 dont les chunks contiennent les ancres nécessaires.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8), leçons de méthode (§9, dont statut 0).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais 429/5xx et statut 0, budget, reprise).

**4.** **[docs/specs/spec-m3-evals.md](docs/specs/spec-m3-evals.md)** : M3a/M3a2 clos, M3b, M3c et M3d1a (questions M3 + distracteurs).



## 3. Prochaine étape

**1.** **Relecture & M3d1b :** Mathis relit `data/eval/distracteurs-m3.md` (`Inutile : oui/non`), Opus valide et commite M3d1a, puis ticket M3d1b (injection des distracteurs dans l'agent + exécution Actions + ~10 notes humaines nouvelles pour tester `v1`).

**2.** **Ticket optionnel M2 (dette mineure) :** tracer réessais et durées dans `agent/trace.py`, restaurer `answers.jsonl` entre runs pour le plan d'appels, écrire les traces de `tests/test_real_agent.py` dans l'artefact.

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Relire les 15 distracteurs dans `data/eval/distracteurs-m3.md` (`Inutile : oui` / `non`).

**2.** Lire les quotas réels de `gemini-3.5-flash-lite` et de `gemma-4-26b-a4b-it` dans la console AI Studio.

**3.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**4.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), les branches fusionnées `ci/agent-run-workflow` et `ci/judge-probe-workflow`, et les autres branches anciennes (`git branch -a`).
