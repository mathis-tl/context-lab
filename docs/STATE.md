# STATE — Routeur du projet Context Lab

Mis à jour : 2026-12-03 (fin de session Architecture M2). Ce fichier est écrasé sur place à chaque fin de tâche.



## 1. Jalon & État actuel

• **`main` (dépôt `mathis-tl/context-lab`) :** à jour de la PR #6 (`b81c912`). M0 (`b7eb3f4`) et M1 (PR #4, `cc805f7`) sont terminés et fusionnés. **M2 n'est pas sur `main`.**

• **M2 (Agent LangGraph) : code écrit et testé en local, acceptation Actions bloquée.** Le code est sur la branche jetable `m2-run-a` (commit `f92094b` = code M2 ; commit `6abb58e` = déclencheur `push` temporaire à ne jamais fusionner). Contenu : `agent/{config,llm,trace,graph,run}.py`, `.github/workflows/agent-run.yml`, `tests/test_agent_*.py`, `tests/test_real_agent.py`, `docs/specs/spec-m2-agent.md`. `bash .claude/check.sh` vert sur cette branche : `218 passed, 4 skipped`. `.venv` : **73 Mo, 44 paquets** (sans `embed`).

• **Bloquant :** le seul appel réel tenté (run Actions `47145869826`, deux tentatives) a reçu HTTP 503 de `gemini-3.1-flash-lite`. Le client M2 ne réessaie que sur 429 : il plante. Cause du 503 lue le 03/12 : saturation du modèle (« high demand »), pas notre requête (détail et runs dans `docs/stack.md` §8). `gemini-3.5-flash-lite` répond 200 (2 appels sur 2).

• **Quota gemini du 03/12 consommé :** au plus 25 appels sur `gemini-3.1-flash-lite` (500/jour), 2 sur `gemini-3.5-flash-lite`, 20 sur Gemma (quotas par modèle).

• **Non mesuré à ce jour :** compteurs de tokens sur de vrais prompts de l'agent (H2), taux de JSON lisible (H3), relance à 0 appel dans Actions (H5), run complet des 40 questions.



## 2. Spécifications vivantes (`docs/specs/`)

**1.** **[docs/stack.md](docs/stack.md)** : choix techniques sourcés, quotas, mesures du 03/12 (§8), leçons de méthode (§9, dont « tous les codes d'erreur d'une API »).

**2.** **[docs/specs/spec-m1-rag-pipeline.md](docs/specs/spec-m1-rag-pipeline.md)** : jalon M1.

**3.** `docs/specs/spec-m2-agent.md` : agent M2 (graphe, trace, cache, budget, reprise). **Présente seulement sur `m2-run-a`.**



## 3. Prochaine étape

**1.** **Ticket M2-fix2 (session Architecture, à écrire, aucun ticket rédigé) :** (a) retry sur 500, 502, 503, 504 avec attente croissante, appels comptés dans `--max-calls`, corps de l'erreur gardé (tronqué à 300 caractères, clé masquée) dans l'exception et la trace ; (b) test local par classe de code (503 puis 200, 503 toujours, 401) ; (c) décision de Mathis encore à confirmer : passer le modèle de l'agent à `gemini-3.5-flash-lite` (1 ligne dans `agent/config.py`, puis mise à jour de `CLAUDE.md` et de `docs/stack.md`), en gardant 3.1 en repli.

**2.** **Puis acceptation Actions (Opus, accord de Mathis) :** run A (`tests/test_real_agent.py`, 15 appels au plus), run complet (200 appels au plus, reprise en code 3), relance avec `require_zero_calls` (H5). Question ouverte : `workflow_dispatch` d'un workflow absent de `main` renvoie 404 ; sur branche jetable il faut un déclencheur `push` temporaire. Choisir entre cette méthode et une PR du seul `agent-run.yml` vers `main`.

**3.** **M3 (Évals et juge calibré) :** après acceptation M2. **Choix de la taille de chunk :** M5. **Avant de rendre le dépôt public :** relire les conditions Gemma.



## 4. À faire par Mathis (hors IA)

**1.** Renseigner l'URL officielle du PDF IFAB dans `data/corpus/SOURCE.md`.

**2.** Vérifier que la clé API de test collée le 27/11 est révoquée.

**3.** Supprimer en fin de M2 les branches jetables `m2-run-a` et `probe-35` (déclencheurs `push` qui lancent des appels API), plus les autres branches gardées (`git branch -a` en liste 7 hors M2, dont `docs/passation-clean` et `docs/regle-autonomie-git` non recensées avant).

**4.** Décider du commit des fichiers de `docs/` modifiés dans `main` (voir `docs/HANDOFF_TRANSITION.md`).
