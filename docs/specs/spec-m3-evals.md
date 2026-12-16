# Spécification M3 — Évals et juge calibré

Statut : M3a clos le 2026-12-05 (`gemma-4-26b-a4b-it`, prompt `v0-min`, run `47538475116`). M3b prêt le 2026-12-05 (`calibration-m2.md`). M3c versionné le 2026-12-05 (`accord_brut = 0,949`, `kappa = 0,809`, `kappa_lineaire = 0,835` sur 39 communes). M3d1a corrigé le 2026-12-05 (`data/questions-m3.json`, 30 questions multi-étapes dont 11 enchaînées, 15 distracteurs plantés). M3d1b implémenté localement le 2026-12-05 (injection du distracteur en fin de liste dans `agent/`, sans appel API). M3d2 clos le 2026-12-05 (choix du fichier de questions dans `agent-run.yml`, run M3 `47568637494`). M3d3a implémenté le 2026-12-05 (snapshot `data/eval/m3-answers.jsonl` + sélection du jeu dans `lab/judge_probe.py` et `judge-probe.yml`, sans lancement).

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

## M3d1a — 30 questions multi-étapes et distracteurs plantés (données seules)

- **Fichiers :**
  - `data/questions-m3.json` : 30 questions multi-étapes (`m01` à `m30`), au format de `data/questions.json`, plus `chained` (booléen), `etapes` (uniquement si `chained: true`, même longueur que `needs`, format `"p.<page> : <apport>"`), `distractor` (`{"chunk_id", "score"}`) uniquement sur les 15 identifiants pairs (`m02` à `m30`), et `distractor_exclude` sur 5 questions (`m04`, `m10`, `m12`, `m18`, `m28`).
  - `rag/questions.py` : `zone_of_page(page)` (`"11"` à `"17"` ou `"modifications"`, `ValueError` hors corpus) et `check_distribution_m3(questions)` contrôlant zones, ids, absence d'ancre partagée avec M1, `distractor` sur les pairs, `chained` (`MIN_CHAINED_M3 = 11`, au moins 11 à `true`), `etapes` (présent ssi `chained`, préfixé par `p.<page> :`) et `distractor_exclude` (chunk_ids `fixed-1600` existants). `check_distribution` reste inchangé.
  - `rag/distractors.py` : `chunk_zones(chunk)`, `pick_distractor(question, chunks)` (prend en compte `distractor_exclude`), `build_review_markdown` (affiche `Enchaînée : oui/non` et les `etapes` si présentes) et CLI `python -m rag.distractors --questions data/questions-m3.json --write`.
  - `data/eval/distracteurs-m3.md` : fiche de relecture humaine des 15 distracteurs (`Enchaînée : oui/non`, étapes, ancres, texte du chunk et `Inutile : ` à remplir).
  - `tests/test_questions_m3.py` : 11 tests sans réseau ni embeddings (7 tests M3d1a + `test_questions_m3_enchainees`, `test_pick_distractor_respecte_exclusion`, `test_distribution_m3_rejette_etapes_mal_formees`, `test_distracteur_m12_sans_decompte_visuel`).
- **Enchaînée vs juxtaposée :** une question est **enchaînée** (`chained: true`) lorsqu'elle décrit une situation sans nommer l'information intermédiaire — **règle : une question est enchaînée seulement si le 2e passage n'est pas trouvable avec les seuls mots de la question** ; le passage 1 qualifie la situation (infraction, Loi, reprise ou sanction) et le passage 2 exploite cette qualification pour donner la réponse finale (tracé dans `etapes`). Une question **juxtaposée** (`chained: false`, sans `etapes`) pose deux sous-questions indépendantes trouvables en parallèle.
- **Corrections M3d1a-fix & M3d1a-fix2 :** en M3d1a-fix, 8 questions corrigées (`m03`, `m07`, `m10`, `m13`, `m24`, `m25`, `m27`, `m06`). En M3d1a-fix2 (relecture indépendante), réécritures `m02`, `m03`, `m07`, `m09`, `m14` ; `chained: false` et suppression d'`etapes` sur 6 questions (`m01`, `m12`, `m13`, `m14`, `m23`, `m25`) ; `distractor_exclude` sur 5 questions (`m04`: `["fixed-1600-0023"]`, `m10`: `["fixed-1600-0033"]`, `m12`: `["fixed-1600-0010", "fixed-1600-0033", "fixed-1600-0034", "fixed-1600-0054", "fixed-1600-0055", "fixed-1600-0056"]` → `fixed-1600-0035`, `m18`: `["fixed-1600-0024"]`, `m28`: `["fixed-1600-0032"]`) ; ancres `m05`, `m08`, `m24` ; formulations `m11`, `m18`, `m20`, `m27`.
- **Règles du jeu :** 30 questions toutes de type `multi` (2 ou 3 ancres sur des pages différentes, dans au moins 2 zones distinctes parmi les 7 Lois 11–17 et `modifications` 179–201) ; chaque zone présente dans au moins 4 questions ; ≥ 11 questions enchaînées ; aucune ancre partagée avec `data/questions.json` ; aucun passage barré (`~~…~~`) ; ancres uniques de 25 à 60 caractères sur une ligne, ≤ 5 mots consécutifs recopiés, réponse ≤ 400 caractères.
- **Règle de choix du distracteur :** sur les 59 chunks `fixed-1600`, score TF-IDF (`tfidf_scores`, `rag/lexical.py`) entre la question et le texte du chunk ; exclusion de tout chunk listé dans `distractor_exclude`, contenant une ancre normalisée (`normalize_for_match`) ou dont les zones (`chunk_zones`) croisent celles des ancres ; meilleur score arrondi à 4 décimales, égalité départagée par le plus petit `chunk_id`, `ValueError` citant l'id si aucun candidat.
- **Chiffres mesurés :**
  - Enchaînées : **11 / 30** (`m02`, `m03`, `m07`, `m08`, `m09`, `m10`, `m15`, `m18`, `m24`, `m27`, `m29`) ; juxtaposées : **19 / 30**.
  - Zones par question : 29 questions couvrent 2 zones distinctes, 1 question couvre 3 zones. Répartition par zone : Loi 11 = 8, Loi 12 = 9, Loi 13 = 8, Loi 14 = 7, Loi 15 = 5, Loi 16 = 8, Loi 17 = 9, `modifications` = 7.
  - Distracteurs : 15 distracteurs sur **12 chunks distincts** (`3 / 15` à cheval sur ≥ 2 zones) ; score TF-IDF min `0,0659`, médian `0,1277`, max `0,206`.

## M3d1b — Injection du distracteur planté dans l'agent (`agent/graph.py`, `agent/run.py`)

- **Décision A (Mathis, 05/12) :** pour les 15 identifiants pairs de `data/questions-m3.json` (portant `distractor`), le chunk `fixed-1600` désigné est injecté **en dernière position** des chunks récupérés au premier passage dans `recuperer`, avec le même en-tête `[Chunk id | pages a-b]` que les autres chunks.
- **Témoin :** les 15 identifiants impairs (et l'ensemble du jeu M2) restent sans distracteur ; `recuperer` renvoie exactement `{"chunks": merged}` lorsque `distractor` est `None` afin de garder les prompts et le cache LLM M2 strictement identiques.
- **Cas « déjà récupéré » et passages suivants :** si la recherche du premier passage ramène déjà le `chunk_id` du distracteur, il reste à sa place d'origine sans doublon et `distracteur_deja_recupere` passe à `True` ; aux passages suivants (`outil` → `recuperer`), `distracteur_traite` bloque toute ré-injection et la déduplication par `id` empêche tout doublon.
- **Garde-fous et trace (`agent/run.py`) :** `run_agent` refuse par `ValueError` toute variante autre que `"fixed-1600"` avant le plan de budget dès qu'une question restante a un `distractor`, et vérifie que chaque `chunk_id` existe dans `make_chunks`. Dans `answers.jsonl`, seules les questions avec distracteur ajoutent `"distractor_id"` et `"distracteur_deja_recupere"` (les questions sans distracteur gardent leurs clés M2 exactes).
- **Vérification locale (sans API) :** 5 tests dédiés dans `tests/test_agent_graph.py` et `tests/test_agent_run.py` (`FakeLLM` + `FakeEmbedder`) ; avec `FakeEmbedder`, 1 question paire sur 15 (`m04`) avait déjà son distracteur ramené par la recherche.

## M3d2 — Choix du fichier de questions dans `agent-run.yml` et run M3

- **Décision A (Mathis, 05/12) :** ajout de l'entrée `workflow_dispatch.inputs.questions` (type `choice`, défaut `data/questions.json`, options `data/questions.json` et `data/questions-m3.json`) passée via `QUESTIONS` à `--questions "$QUESTIONS"`, titre de résumé incluant le fichier, et artefact nommé `agent-run-results-m3` sur M3 (`agent-run-results` par défaut). Caches, secrets, permissions (`contents: read`), `timeout-minutes` (15) et défauts (`max_calls: 200`, `deadline_seconds: 780`) inchangés ; couvert par `tests/test_workflows.py` (6 tests sans réseau).
- **Budget prévu pour le run M3 :** 30 questions × 5 appels max = **150 appels** prévus (`525 000` tokens estimés à 3 500 tokens/appel) sous le plafond `200`, avec ~90 à 110 appels réels attendus d'après la médiane M2 de 3 appels/question, au quota de `15` appels/min (`4,0` s/appel).
- **Gouvernance :** le lancement Actions est différé après relecture humaine des 15 distracteurs (`data/eval/distracteurs-m3.md`) et revue d'Opus ; la notation par le juge des 30 réponses M3 relève du ticket M3d3.
- **Run M3 `47568637494` (05/12, branche `m3-evals`, 10 min 31 s, artefact `agent-run-results-m3`) :** 30 questions terminées sur 30, 113 appels réels (sous les 150 prévus), 0 cache hit (questions nouvelles), 0 erreur, 282 821 tokens (276 521 d'entrée, 6 300 de sortie) ; 4 appels LLM médians par question (max 5) ; `contexte_couvre_ancres` vrai pour 16 questions sur 30, dont 3 sur 11 enchaînées (M2 : 35 sur 40) ; distracteur déjà ramené par la recherche pour `m12` et `m18` (13 autres injectés en fin de liste) ; aucun `distractor_id` dans les `sources` citées. Relecture des 15 distracteurs : 15 `Inutile : oui` (`ff49870`).

## M3d3a — Snapshot des 30 réponses M3 et choix du jeu dans `judge-probe` (sans lancement)

- **Décision A (Mathis, 05/12) :** on fige les 30 réponses du run `47568637494` telles quelles dans `data/eval/m3-answers.jsonl` (copie exacte de l'`answers.jsonl` de l'artefact `agent-run-results-m3`, sha256 `304c8b39d2a2c4c073b658f3be68b2fdd98f575a5e26e5953d680e6e77b962a7`, 18 212 octets, 30 lignes alignées avec `data/questions-m3.json`), en conservant les 14 questions dont le contexte ne contenait pas tous les passages nécessaires.
- **`lab/judge_probe.py` :** ajout de `--questions` (défaut `DEFAULT_QUESTIONS_PATH`) et `--answers` (défaut `DEFAULT_ANSWERS_PATH`) dans `_parse_args` et passage à `run_judge_probe` dans `main` ; validation avant `print_budget_plan` levant `ValueError` avec au plus 5 `id` manquants si une question n'a pas de réponse (réponse en trop tolérée) ; ajout de `"questions": str(questions_path)` dans `summary.json` ; prompt `v0-min`, `build_judge_prompt` et `build_judge_config` inchangés (M2 garde exactement les mêmes prompts et clés de cache).
- **`.github/workflows/judge-probe.yml` :** ajout de `workflow_dispatch.inputs.jeu` (`type: choice`, défaut `"m2"`, options `["m2", "m3", "m5d", "m5d-ref", "m5e", "m5e-ref", "m5e2"]`) ; passage via `env.QUESTIONS` et `env.ANSWERS` (`data/eval/{jeu}-answers.jsonl`) vers `--questions "$QUESTIONS" --answers "$ANSWERS"` sans interpolation de `${{ inputs.* }}` dans `run:` ; titre de résumé incluant `os.environ["JEU"]` ; artefact nommé `judge-probe-<jeu>-<model>` sur `m3`, `m5d`, `m5d-ref`, `m5e`, `m5e-ref` ou `m5e2` (`judge-probe-<model>` sur `m2`) ; pas de cache (`Restaurer le cache du juge` / `Enregistrer le cache du juge`), `permissions`, `timeout-minutes` et `matrix` inchangés. Couvert par `tests/test_judge_probe.py` et `tests/test_workflow_judge_probe.py`.
- **Constat sur les traces du run M3 `47568637494` (mesuré par Opus le 05/12, pistes pour M4/M5 et non corrections M3) :**
  - l'outil `lire_page` n'a été demandé dans aucune des 53 décisions de l'étape « évaluer » ;
  - 9 questions incomplètes ont reçu `assez: true` trop tôt (5 simples, 4 enchaînées), et 5 ont épuisé les 2 relances sans trouver (4 enchaînées) ;
  - passages nécessaires présents dans le contexte : 12 sur 23 pour les questions enchaînées, 31 sur 38 pour les simples ;
  - 3 réponses enchaînées sur 11 sont des refus (« je ne peux pas répondre »), et `m24` répète la même requête 2 fois.

## M3d3b — Snapshot des notes du juge M3 et fiche humaine de 10 cas douteux

- **Run du juge `47571741110` (05/12, `jeu = m3`, prompt `v0-min`, `gemma-4-26b-a4b-it`) :** 42 tentatives au total (30 réponses 200 et 12 erreurs 503 réessayées), 10 853 tokens, 30 réponses notées sur 30 (`juste` : 18, `partiel` : 7, `faux` : 5). Le `notes.jsonl` de l'artefact `judge-probe-m3-gemma-4-26b-a4b-it` est figé octet pour octet dans `data/eval/judge-m3-notes.jsonl` (30 lignes, 13 874 octets, sha256 `c3b30593f182cc51e6ce4f4519be5a96daf5a74990833080e4846006baac7b22`).
- **Croisement mesuré par Opus (`juste` / `partiel` / `faux`) :**
  - questions enchaînées : `4 / 2 / 5` contre simples : `14 / 5 / 0` ;
  - contexte complet (`contexte_couvre_ancres` vrai) : `12 / 3 / 1` contre incomplet : `6 / 4 / 4` ;
  - avec distracteur : `9 / 3 / 3` contre sans distracteur : `9 / 4 / 2` — ce dernier écart n'est pas un effet propre du distracteur car les deux groupes (ids pairs vs impairs) ne posent pas les mêmes questions.
- **Règle de choix des 10 cas douteux (décision de Mathis, 05/12) :** sélection fixe de 10 `qid` dans l'ordre de `data/questions-m3.json` : les 6 réponses notées `juste` avec contexte incomplet (`m03`, `m06`, `m07`, `m15`, `m16`, `m23`), la seule réponse notée `faux` avec contexte complet (`m27`), et les 3 réponses notées `partiel` avec contexte complet (`m12`, `m25`, `m29`).
- **Limite d'interprétation :** l'accord mesuré sur cet échantillon choisi pour ses cas douteux ne sera pas représentatif du jeu M3 entier.
- **Outillage (`lab/calibration.py`) et fiche générée :** `build_sheet(..., titre="M2")` paramètre le titre de l'en-tête (`# Fiche de notation humaine à l'aveugle ({titre})`), `write_sheet(..., qids=None, titre="M2")` filtre sur `qids` dans l'ordre de `questions_path` (lève `ValueError` sur `qid` inconnu) et le CLI expose `--qids` et `--titre` ; M2 reste inchangé octet pour octet. Fiche générée sans fuite du juge ni `contexte_couvre_ancres` : `data/eval/calibration-m3.md` (10 sections, champs `Note : ` vides).

## Clôture M3 — Accord juge / humain sur les 10 cas douteux et décision

- **Mesure locale (sans API, commit `838451e`) :** `uv run python -m lab.agreement --sheet data/eval/calibration-m3.md --judge data/eval/judge-m3-notes.jsonl --out data/eval/accord-m3.json` ; 10 réponses notées par les deux : accord brut `0,900`, kappa `0,808`, kappa linéaire `0,828` (M2 : `0,949` / `0,809` / `0,835` sur 39) ; matrice humain × juge `[[6,0,0],[0,3,1],[0,0,0]]`.
- **Constats :** les 6 réponses `juste` du juge sur contexte incomplet sont `juste` aussi pour Mathis (le juge n'est pas trompé ; `contexte_couvre_ancres` sous-estime la qualité et ne remplace pas le juge) ; seul désaccord `m27` (humain `partiel`, juge `faux` : reprise correcte, position des adversaires fausse).
- **Biais cumulé M2 + M3 :** 3 désaccords sur 49 notes communes (`q15`, `q35`, `m27`), tous dans le sens « juge un cran plus sévère », jamais plus indulgent.
- **Décision (Mathis, 05/12) :** M3 clos avec le prompt `v0-min` ; pas de barème `v1` (voir `docs/PISTES_ABANDONNEES.md`). Conséquence pour M4/M5/M6 : les comparaisons de politiques utilisent le même juge, donc la sévérité constante ne biaise pas les écarts ; les scores absolus sont légèrement sous-estimés et le site doit le mentionner.
