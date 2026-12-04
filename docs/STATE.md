# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-04 (session Architecture, clôture M2 : H5 vérifiée, PR `m2-agent` → `main`). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`main` (dépôt `mathis-tl/context-lab`) :** à jour de la PR #8 (`5c95320`), qui ajoute le workflow `agent-run.yml` (déclenchement manuel seul) et les docs du 03/12. M0 (`b7eb3f4`) et M1 (PR #4, `cc805f7`) sont terminés et fusionnés. **Le code M2 n'est pas sur `main`.**

• **M2 (Agent LangGraph) : terminé.** Accepté sur les 40 questions dans Actions et H5 vérifiée (relance sans changement à 0 appel LLM). Fusion vers `main` par PR. Le code est sur la branche `m2-agent`, poussée sur `origin`, avec les commits M2 `2230765`, M2-fix2 `14af712` (réessais sur 429/5xx, corps d'erreur gardé, échecs par question, modèle `gemini-3.5-flash-lite`) et M2-fix3 `5e5413b` (attente avant réessai plafonnée à 120 s et à l'échéance). `bash .claude/check.sh` vert : `242 passed, 4 skipped`. `.venv` : 73 Mo.

• **Runs d'acceptation (modèle `gemini-3.5-flash-lite`) :**
  - run A `47180554583` (03/12) : 2 tests réels sur 2, 3 questions, 9 appels, JSON lisible 9/9 ;
  - run complet `47364954082` (04/12) : 22 questions sur 40, 77 appels, arrêt propre à 13 min (code 3), 0 erreur API ;
  - reprise `47367871608` (04/12) : 40 questions sur 40, 62 appels réels, 71 réponses servies par le cache sans appel, code 0, 0 erreur API ;
  - H5 `47379710580` (04/12) : relance sans changement, 0 appel réel, 130 réponses servies par le cache (clé `llm-…-47367871608`), 40 questions sur 40, code 0.

• **Mesures sur les 40 questions :** prompt médian 2 345 tokens (max 4 485), contre 3 500 estimés ; 3 appels LLM médians par question (max 5) ; 40 réponses sur 40 avec au moins une source ; 35 questions sur 40 dont les chunks remis à l'agent contiennent les ancres nécessaires. La justesse des réponses n'est pas jugée (M3).

• **Quota gemini consommé :** 9 appels le 03/12, 139 le 04/12 sur `gemini-3.5-flash-lite` (quota quotidien supposé 500, non lu dans la console).



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures (§8, dont l'agent du 04/12), leçons de méthode (§9).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** **[docs/specs/spec-m2-agent.md](docs/specs/spec-m2-agent.md)** : agent M2 (graphe, trace, cache, réessais, budget, reprise, `errors.jsonl`). Présente seulement sur `m2-agent`.



## 3. Prochaine étape

**1.** **Après fusion de la PR M2 :** M3 (Évals et juge calibré), à ouvrir par une sonde puis un ticket.

**2.** **Ticket optionnel (avant M3 ou en parallèle) :** tracer les réessais et la durée de chaque appel dans les traces (écart de 77 appels comptés pour 71 traces au run complet) ; restaurer `answers.jsonl` entre deux runs pour que le plan d'appels affiché soit juste ; écrire les traces de `tests/test_real_agent.py` dans `results/agent-run/` (artefact) et corriger ses docstrings (« 3.1 »).

**3.** **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Lire les quotas réels de `gemini-3.5-flash-lite` dans la console AI Studio.

**2.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md` et vérifier la révocation de la clé de test du 27/11.

**3.** Supprimer les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), la branche fusionnée `ci/agent-run-workflow`, et les autres branches anciennes (`git branch -a`).
