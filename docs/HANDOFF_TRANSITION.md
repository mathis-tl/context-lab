# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-04 (session Exécution, ticket M3a implémenté).



## 1. Ce qui s'est passé

• **Copie figée M2 :** `data/eval/m2-answers.jsonl` téléchargée depuis le run `47367871608` (artefact `agent-run-results`, 40 lignes, 19 330 octets).

• **Sonde du juge (`lab/judge_probe.py`) :** implémentée sans toucher `agent/llm.py` ni `agent/config.py` (`CachedLLMClient`, `transport_gemini`, `extract_tokens`, `DeadlineReached` réutilisés). Enregistre chaque tentative dans `calls.jsonl`, extrait le dernier JSON `{...}` via `parse_note`, gère 404 (`modele_absent: true`), statut 0, `DeadlineReached` et `MaxCallsReached` (code 3), et écrit `summary.json` même en arrêt anticipé.

• **Tests & Workflow :** 9 tests unitaires sans réseau dans `tests/test_judge_probe.py` et workflow `.github/workflows/judge-probe.yml` (matrice `gemma-4-31b-it` / `gemma-4-26b-it`, cache par modèle, `$GITHUB_STEP_SUMMARY`).

• **Documentation :** `docs/specs/spec-m3-evals.md` créée ; `docs/STATE.md` mis à jour sur place.



## 2. Découvertes

• **Longueur des prompts M3a :** sur les 40 questions et réponses M2, les données utiles font au plus 1 024 caractères (~318 jetons avec consigne), sous la borne H9 de 550 jetons/prompt.

• **Comptage du raisonnement :** `CachedLLMClient` utilise `_map_usage` qui omet `thoughtsTokenCount` ; l'enveloppe `send` qui appelle directement `extract_tokens` capture bien les jetons de raisonnement (`raisonnement`) et le nombre de parties `thought: true`.



## 3. Points en suspens

• **Run GitHub Actions `judge-probe.yml` :** en attente de validation/fusion et de lancement manuel pour mesurer H2 (relance 0 appel), H3 (`n_parts_thought`), H5 (existence de `gemma-4-26b-it`) et H9 (jetons réels).

• **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
