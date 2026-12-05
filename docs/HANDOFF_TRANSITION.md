# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution M3d1b).



## 1. Ce qui s'est passé

• **Injection du distracteur (`agent/graph.py`) :** `AgentState` reçoit `distractor`, `distracteur_traite` et `distracteur_deja_recupere` ; `run_question(..., distractor=None)` les initialise. Au 1er passage dans `recuperer`, si `distractor` est fourni et absent de `seen_ids`, il est ajouté en fin de `merged`, sinon `distracteur_deja_recupere=True` sans doublon ; si `distractor` est `None`, le retour reste `{"chunks": merged}`.

• **Garde-fous et journalisation (`agent/run.py`) :** `run_agent` rejette par `ValueError` (avant le budget) toute variante != `"fixed-1600"` si une question restante porte `distractor`, valide l'existence de chaque `chunk_id` dans `make_chunks`, passe `distractor` à `run_question`, et ajoute `distractor_id` + `distracteur_deja_recupere` dans `answers.jsonl` uniquement pour ces questions.

• **Tests et docs :** 5 tests ajoutés (`tests/test_agent_graph.py`, `tests/test_agent_run.py`), `bash .claude/check.sh` vert (`287 passed, 4 skipped`), `docs/specs/spec-m2-agent.md`, `docs/specs/spec-m3-evals.md`, `docs/STATE.md` et ce handoff mis à jour. Aucun appel API, aucun commit.



## 2. Découvertes

• **Exécution M3 sur `FakeEmbedder` :** sur les 15 questions paires de `data/questions-m3.json` avec `FakeEmbedder` et requête fixe, `1` question (`m04`) avait déjà son distracteur ramené par la recherche (`distracteur_deja_recupere=True`), les 14 autres l'ont reçu en fin de liste.



## 3. Points en suspens

• **Validation & M3d2 :** Opus relit les diffs M3d1a + M3d1b, Mathis termine `data/eval/distracteurs-m3.md`, puis ticket M3d2 pour lancer l'agent dans Actions sur `data/questions-m3.json` et collecter ~10 notes humaines nouvelles.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3. **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
