# Spécification M3 — Évals et juge calibré

Statut : M3a clos le 2026-12-05 (`gemma-4-26b-a4b-it`, prompt `v0-min`, run `47538475116`). M3b prêt le 2026-12-05 (`calibration-m2.md`). M3c prêt le 2026-12-05 : mesure outillée de l'accord juge / Mathis (`accord_brut = 0,949`, `kappa = 0,809`, `kappa_lineaire = 0,835` sur 39 communes).

## M3a — Sonde du juge (Gemma 4 31B et 26B sur les 40 réponses M2)

### 1. But

Mesurer quatre propriétés opérationnelles du juge avant la calibration humaine : disponibilité (taux de HTTP 200 / 503 / 429 / 404 / 0), latence (médiane et max), consommation de jetons (entrée, sortie et raisonnement `thoughtsTokenCount`) et lisibilité JSON des notes retournées. La justesse des notes n'est pas encore évaluée à cette étape.

### 2. Fichiers

- `data/eval/m2-answers.jsonl` : copie figée des 40 réponses de l'agent M2 issues du run `47367871608` (artefact `agent-run-results`, 40 lignes, ~19 Ko, contenu non modifié).
- `lab/judge_probe.py` : sonde CLI réutilisant sans modification `CachedLLMClient`, `LLMCallError`, `MaxCallsReached`, `print_budget_plan`, `check_llm_budget` (`agent/llm.py`), `transport_gemini`, `extract_tokens` (`lab/quota_probe.py`) et `DeadlineReached` (`rag/embeddings.py`).
- `tests/test_judge_probe.py` : 9 tests unitaires sans réseau (transport et horloge injectés).
- `.github/workflows/judge-probe.yml` : workflow manuel `workflow_dispatch` (`max_calls` défaut `300`, `deadline_seconds` défaut `660`, car un appel Gemma peut durer 60 s après l'échéance), `permissions: contents: read`, `timeout-minutes: 15`, `uv sync --group dev`, matrice `[gemma-4-26b-a4b-it]` (le 31B est écarté ; l'identifiant `gemma-4-26b-it` répond 404, run `47394168571`) avec `fail-fast: false`, cache `.cache/judge-${{ matrix.model }}.json` (clé de repli par modèle sans empreinte du code, pour garder les notes payées si la sonde change), résumé `$GITHUB_STEP_SUMMARY` et artefact `judge-probe-${{ matrix.model }}`.

### 3. Contrat CLI, configuration et garde-fous

- Commande : `python -m lab.judge_probe --model <id> --max-calls N --deadline-seconds S --out DIR [--cache PATH]`
- Défauts du CLI : `--max-calls 200`, `--deadline-seconds 780` (le workflow passe `300` et `660`), `--out results/judge-probe`, `--cache .cache/judge-<model>.json`.
- Configuration juge : `provider="gemini"`, `model=<id>`, même `url_base` qu'`AGENT_LLM`, `secret_env="GEMINI_API_KEY"`, `rpm=25`, `rpd=14400`, `temperature=0.0`, `max_output_tokens=1024`, `thinking_level="minimal"`, `retry_backoffs=(1.0,) * 8`.
- Prompt provisoire (`JUDGE_PROMPT_VERSION = "v0-min"`) : question, réponse attendue, passages nécessaires (`needs[].anchor` avec page) et réponse de l'agent ; consigne de répondre uniquement par `{"note": "juste"|"partiel"|"faux", "justification": "<une phrase>"}`.
- Plan avant appel : compte les questions absentes du cache, affiche le plan avec `print_budget_plan` et l'estimation basée sur les prompts (`caractères ÷ 4`), refuse avec code `2` et 0 appel si `check_llm_budget` échoue.
- Codes de sortie : `0` en fin normale ou arrêt sur modèle absent (`404` → `modele_absent: true`), `2` si budget refusé, `3` sur `DeadlineReached` ou `MaxCallsReached`. Un statut `0` (erreur réseau ou délai de 60 s) est traité comme un échec par question (`echec: "inconnue 0"`).
- `parse_note(text)` extrait le dernier objet JSON `{...}` du texte et exige `note` dans `{"juste", "partiel", "faux"}` (sinon `None`).

### 4. Format des trois sorties dans `DIR`

- `calls.jsonl` : une ligne par tentative HTTP (réessais compris) avec `{model, qid, status, latency_ms, n_parts_thought, usage, error_status}`. Aucune clé API ni aucun corps complet n'est écrit.
- `notes.jsonl` : une ligne par question traitée : `{qid, note, justification, texte_brut, from_cache}` (`texte_brut` tronqué à 500 caractères) en cas de réponse reçue, ou `{qid, note: null, echec: "<classe> <status>"}` sur `LLMCallError`.
- `summary.json` (écrit même sur arrêt anticipé) : `model`, `prompt_version`, `modele_absent`, `tentatives`, `statuts` (`200`, `503`, `429`, `0`, `autres`), `latence_ms_mediane`, `latence_ms_max`, `questions_notees`, `questions_en_echec`, `questions_restantes`, `json_lisible` (`lisibles`, `reponses_200`, `taux`), `notes` (`juste`, `partiel`, `faux`), `tokens` (`entree`, `sortie`, `total`, `raisonnement`), `calls_made`, `cache_hits`.

### 5. Critère de décision (après le run Actions)

Un modèle est retenu comme juge si, en 2 lancements au plus, les deux conditions suivantes sont réunies :
- au moins **38 questions sur 40** reçoivent une note après réessais ;
- au moins **95 %** des réponses HTTP 200 fournissent un JSON lisible.

En cas d'échec des deux candidats Gemma 4, passage aux replis : réserve xAI, ou correspondance exacte seule (GitHub Models est retiré depuis le 30/07/2026 ; Mistral gratuit et OpenRouter gratuit écartés, voir `docs/PISTES_ABANDONNEES.md`).

## M3a2 — Réglage de `gemma-4-26b-a4b-it` (raisonnement coupé, réessais courts)

- **Constat M3a (`47399745046`) :** `gemma-4-31b-it` écarté (12/40 en 2 runs, 86 % de 503 au 2e, q04 épuisant 1 024 tokens en raisonnement sans JSON). `gemma-4-26b-a4b-it` : 15/40 notées en 660 s, 28/43 tentatives en 503 (0,17 s médian), 13,6 s médian par 200 avec ~509 tokens de raisonnement, 15/15 JSON lisibles.
- **Modifications :**
  - `agent/llm.py` (`CachedLLMClient`) : support optionnel par client de `thinking_level` (`generationConfig.thinkingConfig.thinkingLevel` et clé de cache via `build_llm_params`) et `retry_backoffs` (paliers et nombre de réessais). `AGENT_LLM` inchangé.
  - `lab/judge_probe.py` : `thinking_level="minimal"`, `retry_backoffs=(1.0,) * 8`, `rpm=25`, `JUDGE_PROMPT_VERSION="v0-min"`.
  - `.github/workflows/judge-probe.yml` : matrice réduite à `[gemma-4-26b-a4b-it]`, `max_calls` par défaut à `300`.
- **Critère de décision M3a2 :** conserver `gemma-4-26b-a4b-it` si ≥ 30/40 notées dès le 1er run, ≥ 38/40 en 2 runs au plus, et ≥ 95 % de JSON lisibles sur les réponses 200 ; sinon bascule vers xAI.

## Résultats (runs GitHub Actions sur les 40 réponses M2)

| Run | Modèle et réglage | Notées / 40 | Tentatives en 503 | Latence médiane d'une réponse 200 | JSON lisible |
|---|---|---|---|---|---|
| `47394168571` (04/12) | `gemma-4-31b-it`, raisonnement par défaut | 10 | 18 / 28 | 16,8 s (toutes tentatives) | 10 / 10 |
| `47394168571` (04/12) | `gemma-4-26b-it` | 0 (404, identifiant faux) | — | — | — |
| `47399745046` (04/12) | `gemma-4-31b-it` (reprise par le cache) | 12 en cumul | 19 / 22 | 32,4 s | 2 / 3 (q04 : raisonnement seul) |
| `47399745046` (04/12) | `gemma-4-26b-a4b-it`, raisonnement par défaut | 15 | 28 / 43 | 13,6 s | 15 / 15 |
| `47538475116` (05/12) | `gemma-4-26b-a4b-it`, `minimal`, réessais 8 × 1 s | **39** | 44 / 84 | 1,6 s | 39 / 39 |

- Run retenu `47538475116` : 84 appels, environ 10 600 tokens (8 845 en entrée, 1 742 en sortie, 0 en raisonnement), 0 $ ; notes non calibrées : 32 juste, 6 partiel, 1 faux (q24). Seul échec : q03, statut 0 (délai HTTP de 60 s), non réessayé par le client actuel.
- Critère M3a2 atteint (≥ 30 / 40 au 1er run, ≥ 38 / 40 en ≤ 2 runs, ≥ 95 % de JSON lisible).

## M3b — Statut 0 réessayable et fiche de calibration humaine à l'aveugle

- **Statut `0` réessayable (`agent/config.py`, `agent/llm.py`) :** ajout de `MAX_NETWORK_RETRIES = 2` (un délai coûte jusqu'à 60 s). Dans `_call_real_with_retry`, le statut `0` emprunte le chemin des codes réessayables (`_retry_delay` et garde `DeadlineReached` avant de dormir) avec un compteur réseau séparé ; au 3e statut `0` (ou si `attempt >= max_retries`), lève `LLMCallError(0, corps, essais, "retry_epuise")`. `0` n'est pas ajouté à `RETRY_HTTP_CODES` ; clé de cache, payload et `lab/quota_probe.py` restent inchangés (couvert par `tests/test_agent_llm.py`).
- **Fiche de calibration (`lab/calibration.py`) :**
  - `build_sheet(questions, answers)` génère une fiche Markdown dans l'ordre de `data/questions.json` avec en-tête court (barème `juste` / `partiel` / `faux`, consigne « une note par question, commentaire facultatif ») puis une section par question (`## q01`, `Question :`, `Réponse attendue :`, `Passages :` en lignes `- p.<page> : <anchor>` ou `- (aucun passage spécifié)`, `Réponse de l'agent :`, `Note : `, `Commentaire : `). Lève `ValueError` si les `qid` diffèrent ou se répètent. Exclut `sources`, `n_appels`, `usage`, `trace_ids`, `contexte_couvre_ancres` et toute note du juge.
  - `parse_sheet(text)` lit la fiche et renvoie `{qid: note | None}` (`juste` / `partiel` / `faux`, casse et espaces ignorés, `None` si vide), ou lève `ValueError` en citant le `qid` si la note est hors barème.
  - CLI `uv run python -m lab.calibration --write <chemin>` (entrées par défaut : `data/questions.json` et `data/eval/m2-answers.jsonl`) : refuse d'écraser un fichier existant (code de sortie `1`, contenu préservé).
- **Fiche générée :** `data/eval/calibration-m2.md` (40 sections `## q01` à `## q40`, prête pour la notation à l'aveugle par Mathis). Couvert par `tests/test_calibration.py`.

## M3c — Mesure outillée de l'accord juge / Mathis

- **Fichiers :**
  - `lab/agreement.py` : réutilise `parse_sheet` et `VALID_NOTES` (`lab/calibration.py`) ; expose `LABELS = ("juste", "partiel", "faux")`, `load_judge_notes(path)`, `align(human, judge)`, `confusion(human, judge, qids)`, `cohen_kappa(matrix, weights=None)` (`None` ou `"linear"` avec poids 1 / 0,5 / 0, lève `ValueError` si `p_e == 1`), `disagreements(human, judge, qids)`.
  - `tests/test_agreement.py` : 6 tests unitaires et d'intégration sans réseau sur les 40 questions réelles.
  - `data/eval/accord-m2.json` : rapport généré sur `data/eval/calibration-m2.md` (40 notes humaines) et `data/eval/judge-m2-notes.jsonl` (39 notes valides, `q03 = null`).
- **CLI :** `uv run python -m lab.agreement --sheet data/eval/calibration-m2.md --judge data/eval/judge-m2-notes.jsonl --out data/eval/accord-m2.json` (écrit le JSON arrondi à 3 décimales et affiche 5 lignes de résumé, code de sortie `0`).
- **Mesures M3c (39 communes, `exclues = ["q03"]`) :**
  - Matrice humain (lignes) × juge (colonnes), ordre `juste / partiel / faux` : `[[32, 2, 0], [0, 4, 0], [0, 0, 1]]`.
  - Accord brut : `0,949` (`37 / 39`) ; kappa de Cohen : `0,809` ; kappa pondéré linéaire : `0,835`.
  - Désaccords (2) : `q15` (humain `juste`, juge `partiel`) et `q35` (humain `juste`, juge `partiel`).
- **Décision :** prompt `v0-min` figé (`lab/judge_probe.py` inchangé) ; biais de sévérité du juge sur 2 cas (`q15` omission non demandée, `q35` ajout exact) ; barème explicite `v1` à tester plus tard sur des notes humaines nouvelles.
