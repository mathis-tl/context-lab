# Spécification M5 — Politiques de contexte (`repondre` & `evaluer`)

Statut : **M5a terminé**, **M5b1 & M5b2 mesurés dans Actions** (`643a57d`, `d86e657`), **M5c1 & M5c2 terminés** (`31aff27`), **M5d1–M5d3 validés et fusionnés** (`1dd3fc5`, PR #17 : `−14,0 %` de tokens, 28/30 notes identiques), **M5e1–M5e4 implémentés en local** (0 appel API) sur la branche `m5e-fusion`.

## 1. But

Rejouer le prompt figé de l'étape `repondre` des 30 questions M3 (`data/eval/m3-repondre-contexts.json`) selon 3 politiques de sélection des chunks, chacune répétée 2 fois pour mesurer le bruit : `top-3`, `top-5` et `oracle`. Les réponses sont ensuite notées par le juge calibré (`gemma-4-26b-a4b-it`) pour comparer la qualité obtenue au nombre de tokens consommés face à la référence `complet` (M3 / M4).

## 2. Définitions des politiques

L'ordre des chunks est celui des segments `type == "chunk"` du contexte figé (`data/eval/m3-repondre-contexts.json`, ordre de recherche). Tous les segments non-`chunk` sont conservés dans l'ordre d'origine.

- **Chunks récupérés :** chunks dont `distracteur == false` dans `data/eval/m4-chunk-importance.json` (`questions[qid].chunks[]`).
- **`top-k` ($k \in \{3, 5\}$) :** conserve les $k$ premiers chunks récupérés, **plus le distracteur s'il existe** (15 questions M3 ont un distracteur planté, dont 13 en position 5, 1 en position 4 et 1 en position 1).
- **`oracle` :** conserve exactement les chunks dont `delta < 0` dans `questions[qid].chunks[]` sur les 30 questions (instables comprises) ; 0 chunk conservé est autorisé (équivalent à `sans-chunks`, mesuré sur 6 questions).

## 3. Contrats des modules

### `lab/ablation.py`

- `NIVEAUX_M4 = ("bruit", "groupe", "chunk")` (défaut de `run_ablation` et `--niveaux` : un lancement sans option n'inclut jamais `politique`).
- `NIVEAUX_ORDRE = ("bruit", "groupe", "chunk", "politique")` ; `DEFAULT_IMPORTANCE_PATH = Path("data/eval/m4-chunk-importance.json")`.
- `build_policy_variants(qid, segments, importance_q)` : produit dans l'ordre `top-3-rep-1`, `top-3-rep-2`, `top-5-rep-1`, `top-5-rep-2`, `oracle-rep-1`, `oracle-rep-2` (`niveau="politique"`, `repetition` 1 ou 2, `retires` = ids `chunk-...` retirés, `prompt` via `assemble_prompt`, `tokens_est`). Lève `ValueError` si les `chunk_id` du contexte et de `importance_q["chunks"]` divergent.
- `run_ablation(..., importance_path=DEFAULT_IMPORTANCE_PATH)` : lit `importance_path` uniquement si `"politique"` est dans `niveaux`, ajoute les variantes après la vérification SHA-256 des 30 prompts complets, et conserve budget, cache et codes de sortie (`0` fini, `2` budget refusé, `3` arrêt borné sur `DeadlineReached`, `MaxCallsReached` ou `LLMCallError(classe="retry_epuise")`). Les classes `fatale` et `inconnue` remontent sans être attrapées.
- `summary.json` : contient la clé `arret` (`null` si fini, `"echeance"`, `"plafond"`, ou `"retry_epuise HTTP <status>"`).
- CLI : `uv run python -m lab.ablation run --niveaux politique [--importance PATH]`.

### `lab/ablation_judge.py`

- Trie et note les lignes `niveau == "politique"` après `bruit`, `groupe`, `chunk`. `notes_par_niveau` est initialisé sur `NIVEAUX_M4` et ajoute `"politique"` à la volée dès qu'une ligne politique est traitée.

### `lab/policy_report.py`

- Entrées : `--notes` (JSONL juge M5), `--answers` (JSONL réponses M5 pour `tokens_est` et `retires`), `--m3-notes` (`data/eval/judge-m3-notes.jsonl`), `--importance` (`data/eval/m4-chunk-importance.json`), `--questions` (`data/questions-m3.json`), `--m4-notes` (`data/eval/m4-ablation-notes.jsonl`, obligatoire), `--m4-answers` (`data/eval/m4-ablation-answers.jsonl`, obligatoire).
- Rangs : `faux = 0`, `partiel = 1`, `juste = 2` (réutilise `lab/ablation_report.py`).
- Sortie (`--out data/eval/m5-policies.json`, code `1` si existant sans `--force`) :
  - `complet` : référence M3 + `rep-1`/`rep-2` M4 (`tokens_prompt_moyen` jamais `None`) ;
  - `politiques` (`top-3`, `top-5`, `oracle`) : `tokens_chunks` (somme sur les 30 questions), `tokens_prompt_moyen`, `rang_moyen` (`toutes` et `stables`, moyenne des 2 répétitions), `vs_m3` (`baisse` / `egal` / `hausse` par répétition sur `toutes` et `stables`), `accord_rep`.
- Lève `ValueError` sur : doublon `(qid, variante)`, note nulle ou hors barème, `qid` inconnu, politique incomplète (`!= 2 * N` lignes, soit 60 pour 30 questions), fichier M4 absent, note M4 `rep-1`/`rep-2` ou réponse M4 `rep-1` manquante (aucun repli silencieux).

## 4. Workflows & Budget prévu (0 appel lancé en local)

- **`.github/workflows/ablation-run.yml` :** option `politique` ajoutée à `niveaux` (défaut inchangé `"bruit,groupe"`) ; `data/eval/m4-chunk-importance.json` ajouté au `hashFiles` des clés de cache.
- **`.github/workflows/ablation-judge.yml` :** nouvelle entrée `answers` (`string`, défaut `data/eval/m4-ablation-answers.jsonl`) passée par `env` à `--answers`, et hashée dynamiquement via `hashFiles(inputs.answers)` dans les 3 clés de cache.
- **Volumes et budget prévus sur les 30 questions M3 :**
  - `180` variantes `politique` (`60` par politique) ;
  - prompts identiques au complet (couvert par le cache M4 `rep-1`/`rep-2` dans Actions) : `13` questions pour `top-5` + `1` pour `oracle` = `28` variantes → **`152` appels agent réels** avec cache M4 (`180` sans cache, estimation `630 000` tokens d'entrée affichée localement par `--max-calls 0`) ;
  - tokens de chunks cumulés sur 30 questions (référence `complet` = `89 649`) : `top-3` = `42 133` (`47 %`), `top-5` = `65 661` (`73 %`), `oracle` = `24 409` (`27 %`) ;
  - appels juge : `<= 180` (couvert par `max_calls` défaut `314`).
- **Exécutions Actions observées (07/12, avant M5a2) :**
  - run `47839330612` : `32 / 180` variantes écrites, `37` appels effectués, arrêt en code `1` sur HTTP 503 (`LLMCallError(classe="retry_epuise")`) ; cache sauvé (`3,6 Ko`) ;
  - run `47841156649` : `32` hits cache relus (`0` nouvelle variante), `5` appels en HTTP 503, arrêt en code `1`. M5a2 convertit cet arrêt en code `3` avec `summary.json["arret"] = "retry_epuise HTTP 503"`.

## 5. Résultats M5a (mesurés dans Actions)

- **Couverture & commits :** `180/180` réponses (4 runs, `204` appels) et `180/180` notes (10 passages juge, contrôle `47882467555` à `0` appel), commits `09c5056` et `e81da56`.
- **Qualité vs tokens sur les 25 questions stables (baisses de note vs M3 en `rep-1 / rep-2`) :**
  - `complet` : `0 / 0` baisses (`3 114` tokens de prompt moyens) ;
  - `top-5` : `9 / 9` baisses (`2 314` tokens, `−26 %`) — `22` réponses à prompt identique au complet (`0` baisse), `28` à prompt réduit (`18` baisses) ;
  - `top-3` : `11 / 12` baisses (`1 530` tokens, `−51 %`) ;
  - `oracle` : `6 / 8` baisses (`939` tokens, `−70 %`).
- **Conclusion M5a :** aucune politique ne garde la qualité ; `oracle` baisse quand il ne garde que `1` à `2` chunks sur `6` à `10` (perte de redondance).

## 6. M5b1 — Sonde des scores de similarité (0 appel LLM)

- **But :** calculer, pour chaque chunk des `30` contextes figés M3 (`data/eval/m3-repondre-contexts.json`, variante `fixed-1600`), sa similarité cosinus avec la question d'origine (`score_question`) et avec chaque requête de recherche de l'agent (`scores_requetes`, `score_max_requetes`) afin d'évaluer si ce score sépare les chunks `utile` des chunks `neutre` de M4.
- **`lab/relevance_probe.py` :**
  - `parse_history_queries(text) -> list[str]` : extrait les requêtes dans l'ordre depuis le segment `history` (`planifier: <requête>` puis `outil: chercher(<requête>)`, `53` requêtes sur `30` contextes) et lève `ValueError` sur toute ligne non reconnue (ex. `outil: lire_page(3)`).
  - `simulate_context_order(query_vecs, chunk_vecs_by_id, distractor_id, k=5) -> list[str]` : fusionne sans doublon les top-`k` chunks de chaque requête sur les `59` chunks `fixed-1600`, en ajoutant `distractor_id` après la 1re requête s'il n'a pas été récupéré.
  - `compute_relevance_scores(contexts, questions, importance, chunks_by_id, embedder) -> dict` : suit le même chemin d'embedding que l'agent (`embed_in_batches` + `doc_prefix`/`query_prefix`), produit `modele`, `nb_reproduits` et pour chaque `qid` : `requetes`, `reproduction`, `ordre_simule`, et la liste `chunks` (`chunk_id`, `rang`, `distracteur`, `statut`, `delta`, `tokens`, `score_question`, `scores_requetes`, `score_max_requetes`).
  - CLI : `python -m lab.relevance_probe --out results/relevance/scores.json [--fake]` (`--fake` retourne toujours code `0` ; sans `--fake`, écrit toujours `--out` et retourne `1` si `nb_reproduits < 30`).
- **`.github/workflows/relevance-probe.yml` :** `workflow_dispatch` seul (sans entrée ni secret), `permissions: contents: read`, `timeout-minutes: 15`, `uv sync --group dev --group embed`, cache `.cache/fastembed` partagé avec `embed-eval.yml`, `REAL_MODEL_TESTS=1 uv run pytest tests/test_real_relevance.py -q` avant la CLI, puis upload de `results/relevance/` (artefact `relevance-scores`, sans `if: always()`).
- **Résultats M5b1 (run `48013732960`, scores versionnés en `9e6a015` dans `data/eval/m5-relevance-scores.json`) :**
  - `30 / 30` ordres de contexte reproduits à l'identique ;
  - AUC `utile > neutre` : `0,574` pour la similarité avec la question (`score_question`), `0,637` pour la similarité relative au meilleur chunk de la question, `0,644` pour la meilleure similarité avec une requête de l'agent (`score_max_requetes`), contre `0,585` pour le rang.

## 7. M5b2 — Élagage par pertinence (0 appel LLM en local)

- **Règle d'élagage :** pour chaque question, un chunk non distracteur est conservé si `score_question(chunk) - max(score_question des chunks non distracteurs) >= -seuil`, avec `seuil` dans `{0,05 ; 0,08}` (`SEUILS_PERTINENCE = (0.05, 0.08)`). Tout distracteur est conservé (même règle que `top-k` en M5a).
- **`lab/ablation.py` :**
  - `DEFAULT_RELEVANCE_PATH = Path("data/eval/m5-relevance-scores.json")` ; `"pertinence"` ajouté en fin de `NIVEAUX_ORDRE` (`NIVEAUX_M4` inchangé).
  - `build_relevance_variants(qid, segments, relevance_q, seuils=SEUILS_PERTINENCE)` produit `pert-05-rep-1`, `pert-05-rep-2`, `pert-08-rep-1`, `pert-08-rep-2` (`niveau="pertinence"`), conserve les segments non-chunk et l'ordre d'origine, et lève `ValueError` si la liste ordonnée des `chunk_id` diffère de celle du contexte.
  - `run_ablation(..., relevance_path=DEFAULT_RELEVANCE_PATH)` et CLI `--relevance` activent ce niveau uniquement si `"pertinence"` est demandé (`120` variantes sur M3 : `55,9 %` et `76,2 %` des tokens de chunks gardés, `2` et `8` questions inchangées).
- **`lab/policy_report.py` :** paramètre `politiques: Sequence[str] = POLICIES` dans `compute_policy_report` et option CLI `--politiques` (défaut `top-3,top-5,oracle`).
- **`.github/workflows/ablation-run.yml` :** option `pertinence` ajoutée à `niveaux` et `'data/eval/m5-relevance-scores.json'` ajouté dans les 3 `hashFiles` du cache. Comme les caches Actions sont isolés par branche, `m5b-pertinence` ne partage pas le cache de `m5-politiques` (`120` appels prévus).

## 8. M5b2 (résultats) & M5c — Contextes `evaluer`

- **Résultats M5b2 dans Actions (`643a57d`, `d86e657`) sur les 25 questions stables (baisses `rep-1` / `rep-2` vs M3) :**
  - `pert-08` : `6 / 6` baisses (`2 403` tokens de prompt moyens, `−23 %`, note moyenne `1,24`) ;
  - `pert-05` : `9 / 9` baisses (`1 796` tokens de prompt moyens, `−42 %`, note moyenne `1,06`) ;
  - aucune baisse sur les prompts identiques au complet.
- **Répartition des tokens par étape sur le run M3 (`47568637494`, 113 traces) :**
  - `repondre` : `37 %` des tokens de prompt ;
  - `evaluer` : `62 %` des tokens de prompt (`53` appels pour `170 665` tokens, `95 %` de chunks) ; répartition par question : `13 × 1` appel, `11 × 2`, `6 × 3` ; segments : `53` `system`, `53` `question`, `366` `chunk`, `53` `history`, `0` `tool_output` (`0` `parse_error`). Décisions `"assez"` : appel 1 (`13` `true`, `17` `false`), appel 2 (`11` `true`, `6` `false`), appel 3 (`1` `true`, `5` `false`, ignorée par `route_after_evaluer` dès `tours >= MAX_TOURS = 2`).
- **M5c1 — Gel des contextes `evaluer` (`lab/ablation.py`, 0 appel LLM) :**
  - `freeze_contexts(..., node="evaluer")` (et CLI `freeze --node evaluer`) produit `data/eval/m3-evaluer-contexts.json` (`variant`, `run`, `node="evaluer"`, `questions` indexé par nom de trace `m09-4`, ordonné par `qid` puis numéro d'appel, avec `qid`, `rang_evaluer`, `segments` sans texte sur les chunks, `prompt_sha256`, `decision_m3`). Lève `ValueError` si `node` invalide, question sans trace `evaluer` ou `"assez"` absent.
  - Fixtures : `tests/fixtures/m3-traces-mini/` (`m09-1` à `m09-5`) pour `test_freeze_evaluer_counts`.
- **Décision de Mathis (08/12) :** la validation finale supprimera l'appel `evaluer` de rang 3, ignoré par le graphe (`6` appels sur `53` et `24 377` tokens, soit `8,8 %` des tokens de l'agent en M3).
- **M5c2 — Politiques de contexte pour `evaluer` (local, 0 appel LLM) :**
  - **Périmètre :** `47` contextes de `rang_evaluer` 1 (`30`) et 2 (`17`), les `6` contextes de rang 3 étant exclus des variantes mais vérifiés en SHA-256 (`53/53`).
  - **4 politiques × 2 répétitions (`376` variantes, `342` appels réels attendus car `17` contextes `ev-pert08` × `2` = `34` prompts identiques à `ev-complet`) :**
    - `ev-complet` : contexte complet (`2 805` tokens de prompt moyens) ;
    - `ev-top3` : `3` premiers chunks non distracteurs + distracteur (`1 532` tokens moyens) ;
    - `ev-pert08` : distracteur + non-distracteurs avec `score_question - max(score_question des non-distracteurs du contexte) >= -0,08` (`2 264` tokens moyens, `17` contextes inchangés) ;
    - `ev-tronc400` : tous les chunks conservés (`retires=[]`) avec corps coupé à `400` caractères (`868` tokens moyens, en-tête `[Chunk <id> | pages a-b]\n` et `\n\n` inchangés).
  - **`lab/ablation.py` :** `DEFAULT_EVALUER_CONTEXTS_PATH`, `"evaluer"` ajouté à `NIVEAUX_ORDRE` (`NIVEAUX_M4` inchangé), `build_evaluer_variants(key, segments, importance_q, relevance_q)`, `run_ablation(..., evaluer_contexts_path=...)` et CLI `--evaluer-contexts`. Les lignes `evaluer` ajoutent `qid_m3`, `rang_evaluer` et `assez` (`bool` via `parse_json_tolerant` ou `None` avec `parse_error: true`), avec `reponse` brute et `sources: []`. Le plan budgétaire (`uncached_count`) affiche `376` sans déduplication.
  - **`lab/evaluer_report.py` :** CLI `--answers PATH --out data/eval/m5-evaluer-policies.json [--force]`. Calcule par variante et par `rang_evaluer` : `tokens_prompt_moyen`, `parse_errors`, `accord_rep`, `vs_m3` et `vs_complet` (`egal`, `assez_au_lieu_de_chercher`, `chercher_au_lieu_de_assez`). Lève `ValueError` sur doublon, ligne manquante (`!= 2 × 47`) ou clé inconnue.
  - **`.github/workflows/ablation-run.yml` :** option `evaluer` ajoutée à `niveaux` et `'data/eval/m3-evaluer-contexts.json'` ajouté dans les `3` `hashFiles` du cache.

## 9. M5d1 — Politique `evaluer-m5` dans l'agent (local, 0 appel LLM)

- **But :** brancher la politique retenue en M5c2 dans l'agent LangGraph via `politique="evaluer-m5"` (défaut `"aucune"` strictement inchangé).
- **`agent/config.py` :** `POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5")`, `SEUIL_PERT_EVALUER = 0.08`.
- **`agent/graph.py` :**
  - `filtre_pertinence(chunk_ids, scores, distractor_id, seuil)` : conserve l'ordre d'origine, garde toujours `distractor_id` en l'excluant du calcul du max, garde tout non-distracteur à `score - max >= -seuil`, conserve tout s'il n'y a aucun non-distracteur, et lève `ValueError` si un `chunk_id` manque dans `scores` ;
  - `scores_question(question, chunks, embedder, vector_cache)` : vectorise la question (`embed_queries` + `query_prefix`) et les `embed_text` des chunks (`embed_documents` + `doc_prefix`) via `embed_in_batches`, puis calcule le cosinus sans importer `lab/` ;
  - `build_agent_graph(..., politique="aucune")` : lève `ValueError` hors `POLITIQUES_CONTEXTE` ; avec `"evaluer-m5"`, (R1) route `recuperer` vers `repondre` dès `tours >= max_tours` et (R2) applique `filtre_pertinence` au 1er `evaluer` (`tours == 0`) sur une copie `{**state, "chunks": chunks_gardés}` sans altérer `state["chunks"]`.
- **`agent/run.py` & `.github/workflows/agent-run.yml` :** option `--politique` et entrée `politique` (`aucune` / `evaluer-m5`, défaut `aucune`), clé `"politique"` dans `summary.json`, et artefact `agent-run-results-m3-evaluer-m5` si `questions == 'data/questions-m3.json'` et `politique == 'evaluer-m5'`.
- **`tests/test_real_relevance.py` :** `test_agent_scores_match_relevance` (sous `REAL_MODEL_TESTS=1`) vérifie que `scores_question` reproduit `m5-relevance-scores.json` à `1e-6` près et que `filtre_pertinence` retrouve `ev-pert08` sur les 30 contextes de rang 1.

## 10. M5d2 — Juge sur les 30 réponses du run `evaluer-m5` (local, 0 appel API)

- **Sonde `relevance-probe.yml` (run `48391824821`, 0 appel LLM) :** `2 passed` ; `test_agent_scores_match_relevance` vert avec `FastembedEmbedder` (scores de l'agent = M5b1 à `1e-6`, filtre = `ev-pert08` sur 30/30 contextes de rang 1).
- **Run de validation M5d (`agent-run.yml`, run `48514512376`, politique `evaluer-m5`) :** 30/30 questions traitées en 1 lancement, 112 appels, 0 erreur, `234 699` tokens de prompt contre `276 521` pour le run M3 `47568637494` (`−15,1 %`). Par étape : `planifier` 30 appels, `2 413` tokens (identique) ; `evaluer` 53 → 48 appels, `170 665` → `131 219` tokens (`−23 %`, 1er `evaluer` moyen `2 551` → `2 078`) ; `repondre` `103 443` → `101 067` tokens.
- **Limite de la comparaison :** le run repart de zéro, il ne rejoue pas les contextes M3. Requête de `planifier` différente de M3 pour 23/30 questions (bruit de répétition déjà mesuré en M4b), donc chunks vus par `repondre` identiques à M3 pour 7/30 seulement. Décision du 1er `evaluer` identique 26/30 ; les 4 écarts (`m08`, `m12`, `m25`, `m30`) ont tous une requête `planifier` différente et vont dans les deux sens (2 vers « assez », 2 vers « chercher ») : non attribuables à R2 (M5c2 sur contextes figés : 30/30). Le gain de `−15,1 %` inclut donc une part de bruit de récupération.
- **Snapshot figé :** `data/eval/m5d-answers.jsonl` (copie octet pour octet de `.agent-work/m5d-answers-48514512376.jsonl`, sha256 `b0390e5e35a8cd05374817f742c4fbe2920d67e95b281ae0d0bbaad996ad9029`, 30 lignes alignées sur `data/questions-m3.json`).
- **`.github/workflows/judge-probe.yml` :** ajout du choix `m5d` dans `inputs.jeu` (`options: [m2, m3, m5d]`, défaut `m2` inchangé), `QUESTIONS` et `ANSWERS` généralisés (`format('data/eval/{0}-answers.jsonl', inputs.jeu)`), artefact nommé `judge-probe-m5d-<model>` (inchangé pour `m2` et `m3`), caches, secret et plafonds inchangés. Couvert par `tests/test_workflow_judge_probe.py`.
- **Juge M5d (`judge-probe.yml`, `jeu=m5d`, run `48781563816`) :** 30/30 notées, 0 échec, 44 appels Gemma (réessais inclus), JSON lisible 30/30 ; notes `data/eval/judge-m5d-notes.jsonl` : 17 `juste`, 6 `partiel`, 7 `faux` (note moyenne 1,33 sur 2 contre 1,43 en M3 : 18 / 7 / 5). Notes identiques à M3 pour 25/30 questions ; 4 baisses (`m13` partiel→faux, `m22` juste→partiel, `m23` juste→partiel, `m25` partiel→faux), 1 hausse (`m08` partiel→juste). `m13`, `m22`, `m23` font partie des 5 questions instables de M4 (note qui change sans retrait de chunk) et leur requête `planifier` diffère de M3. `m25` est la seule baisse non expliquée par l'instabilité connue : 1er `evaluer` passé de « chercher » à « assez » (3 appels au lieu de 4), ancres non couvertes ; requête `planifier` différente de M3, donc effet de R2 non isolable sur ce run.

### M5d3 — Jeu de référence `m5d-ref` dans `judge-probe` (local, 0 appel API)

- **Run de référence (`agent-run.yml`, run `48791250354`, `politique=aucune`) :** 30/30, 0 erreur, 44 appels réels + 69 lus dans le cache LLM du run `48514512376`. Requête `planifier` identique au run `evaluer-m5` pour 30/30 questions : comparaison appariée, seule la politique diffère au départ. Tokens de prompt (cache compris, repris des traces d'origine) : référence `272 813` contre `234 699` (`−14,0 %`) ; `evaluer` 53 → 48 appels, `168 850` → `131 219` (`−22 %`) ; `repondre` `101 550` → `101 067`. Décision du 1er `evaluer` identique 27/30 : `m06`, `m13` (filtré → « chercher », référence → « assez ») ; `m25` (filtré → « assez », référence → « chercher » ; ancres couvertes par la référence seulement). Ancres couvertes dans le contexte final : 15/30 contre 13/30. Réponses finales identiques mot pour mot 20/30 ; différentes : `m02, m06, m07, m09, m13, m15, m21, m24, m25, m30`.

- **Snapshot figé :** `data/eval/m5d-ref-answers.jsonl` (copie octet pour octet de `.agent-work/m5d-ref-answers-48791250354.jsonl`, issu du run de référence `agent-run.yml` `48791250354` avec `politique=aucune`, sha256 `1ced71efb2d1aebe31d111aebb04c9112920d90a083246f7979feb4c384525d7`, 30 lignes alignées sur `data/questions-m3.json`, 0 `reponse` vide).
- **`.github/workflows/judge-probe.yml` :** ajout du choix `m5d-ref` dans `inputs.jeu` (`options: [m2, m3, m5d, m5d-ref]`, défaut `m2` inchangé) ; `QUESTIONS` = `data/questions-m3.json`, `ANSWERS` = `data/eval/m5d-ref-answers.jsonl` et artefact `judge-probe-m5d-ref-<model>` sans autre modification. Couvert par `tests/test_workflow_judge_probe.py`.
- **Juge de référence (`judge-probe.yml`, `jeu=m5d-ref`, run `48801775474`) :** 30/30 notées, 0 échec, 13 appels Gemma + 20 lus dans le cache du juge ; notes `data/eval/judge-m5d-ref-notes.jsonl` : 17 `juste`, 8 `partiel`, 5 `faux` (moyenne 1,40 sur 2). **Comparaison appariée référence → `evaluer-m5` :** 28/30 notes identiques (dont 20/20 réponses mot pour mot identiques), 2 baisses (`m13` partiel→faux, question instable de M4, 1er `evaluer` passé à « chercher » ; `m25` partiel→faux, bascule risquée « assez au lieu de chercher » avec ancres perdues, attribuée à R2), 0 hausse ; moyenne 1,40 → 1,33. **Résultat M5 retenu :** `−14,0 %` de tokens de prompt de l'agent, 28/30 notes identiques, 1 baisse clairement causée par la politique.

## 11. M5e1 — Politique `fusion` : évaluer et répondre dans le même appel (local, 0 appel API)

- **But :** ajouter une 3e politique `fusion` (`agent/config.py` : `POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5", "fusion")`). Quand le contexte suffit, l'appel `evaluer` rédige directement la réponse finale et ses sources, et l'appel `repondre` disparaît ; `aucune` et `evaluer-m5` restent strictement inchangées (prompts et comportement).
- **Hypothèses :**
  - **H1 :** sur `data/eval/m3-evaluer-contexts.json` et `m3-repondre-contexts.json`, la suite des segments hors `system` est identique pour 30/30 questions entre le dernier `evaluer` et `repondre`.
  - **H2 :** sur ces contextes figés M3 (à 1 token / 4 caractères), 24/30 questions finissent par `evaluer` à `assez=true` ; avec le prompt fusionné (357 caractères contre 190), l'estimation passe de 249 627 à 155 696 tokens (**−37,6 %**, dont −9,8 % pour le retrait du 3e `evaluer` R1). Mesure réelle attendue en M5e2.
  - **H3 :** `aucune` et `evaluer-m5` inchangées, prouvé par `test_aucune_prompts_inchanges` contre `tests/fixtures/prompts-politiques-m5e.json` (générée avant modification de `agent/`).
  - **H4 :** sous `fusion`, les appels sont bornés à 4 par question (`planifier` + 2 `evaluer` max via R1 + 1 `repondre` max), sous `MAX_CALLS_PER_QUESTION = 5`, prouvé par `test_fusion_tours_max_repondre`.
  - **H5 :** Les caches Actions sont isolés par branche (vérifié le 15/12 : caches de la référence M5d sur `refs/heads/m5d-validation`, invisibles depuis `m5e-fusion`). Le repli `llm-${{ runner.os }}-` de `restore-keys` existait déjà et ne sert pas ici. L'appariement M5e2 se fait sur `m5e-fusion` : run `fusion` d'abord, puis run `aucune`, qui relit les 30 `planifier` dans le cache (méthode M5d).
- **Prompt fusionné (`evaluer` sous `fusion`, aucun élagage `pert-08`) :** segment système `id="sys-eval-fusion"`, `source="prompt_evaluer_fusion"`, texte exact : `Tu dois évaluer si le contexte suffit pour répondre à la question. S'il suffit, réponds à la question en t'appuyant uniquement sur le contexte fourni. Réponds en JSON : {"assez": true, "reponse": "...", "sources": ["id_chunk", ...]} si le contexte suffit, sinon {"assez": false, "action": "lire_page"|"chercher", "requete": string|null, "page": int|null}.\n\n`.
- **Routage & repli (`agent/graph.py`) :**
  - `AgentState` ajoute `repondu: bool` (initialisé à `False` dans `run_question`) ; validation des sources factorisée dans `_valider_sources(state, raw_sources, trace_ids)` appelée par `repondre` et par `evaluer` sous `fusion`.
  - Si `assez` est vrai et `reponse` est une chaîne non vide : renseigne `reponse`, `sources` validées et `repondu = True`, et `route_after_evaluer` renvoie `END` (trace nommée `evaluer`).
  - Si `assez` est faux : comportement inchangé (`outil` → `recuperer`, et `route_after_recuperer` R1 renvoie vers `repondre` dès `tours >= max_tours`).
  - Dans tout autre cas (JSON illisible après réessai ou `assez` vrai sans réponse) : `assez = True`, `repondu = False`, consigne `repli_fusion: true` dans la dernière trace `evaluer` (sans modifier `history`), passage par `repondre`.
- **Workflow (`.github/workflows/agent-run.yml`) :** option `fusion` ajoutée à `inputs.politique` et nom d'artefact `agent-run-results-m3-fusion` prioritaire si `questions == 'data/questions-m3.json'` et `politique == 'fusion'`.
- **Tests (`tests/test_agent_graph.py`, `tests/test_workflows.py`) :** `test_aucune_prompts_inchanges`, `test_fusion_repond_des_premier_evaluer`, `test_fusion_cherche_puis_repond`, `test_fusion_tours_max_repondre`, `test_fusion_repli_vers_repondre`, `test_fusion_sources_invalides_retirees`, `test_fusion_prompt_systeme_exact`, `test_workflow_agent_run_politique`, `test_workflow_agent_run_cache_llm_repli`.

### M5e2 — Runs appariés `fusion` / `aucune` et ajout dans `judge-probe` (local, 0 appel API)

- **Runs `agent-run.yml` sur `m5e-fusion` (15/12) :**
  - `49625494974` (`politique=fusion`) : 30/30 questions, 80 appels, 0 erreur ;
  - `49628970257` (`politique=aucune`, référence appariée) : 30/30 questions, 90 appels réels + 30 `planifier` lus dans le cache du run `fusion`, 0 erreur.
- **Mesures appariées (recalculées depuis les traces, la trace en cache reprend les `prompt_tokens` de la trace `fusion` de même empreinte, 0 trace sans origine) :**
  - **référence `aucune`** : 274 025 tokens de prompt (`planifier` 2 413, `evaluer` 167 636 en 52 appels, `repondre` 103 976 en 30 appels) ;
  - **`fusion`** : 154 202 tokens (`planifier` 2 413, `evaluer` 134 149 en 44 appels, `repondre` 17 640 en 4 appels), soit **−43,7 %** ;
  - 26 questions sur 30 répondues directement par `evaluer`, 0 `repli_fusion`, 0 `parse_error`, 0 source invalide ;
  - ancres couvertes par le contexte final : 15/30 en référence, 12/30 en `fusion` (perdues : `m16`, `m19`, `m20`, `m25` ; gagnée : `m07`).
- **Snapshots figés :** `data/eval/m5e-answers.jsonl` (sha256 `68b6c1bd36732643044bb063d147e7587da9c1f1c09046a39873f5f70c3a9cdf`, 30 lignes) et `data/eval/m5e-ref-answers.jsonl` (sha256 `a92590e51f5fadcff5b567f2153443476480fb8c2d16e1082b3465c82cc235ca`, 30 lignes).
- **`.github/workflows/judge-probe.yml` :** ajout des choix `m5e` et `m5e-ref` dans `inputs.jeu` (`options: [m2, m3, m5d, m5d-ref, m5e, m5e-ref]`, défaut `m2` inchangé), sans autre modification. Couvert par `tests/test_workflow_judge_probe.py`.

### M5e3 — Notes M5e figées et politique `fusion-2` (local, 0 appel API)

- **Résultats finaux du juge (H1) :** runs `judge-probe.yml` `49761587501` (`jeu=m5e`, `fusion`) et `49761904471` (`jeu=m5e-ref`, `aucune`), figés dans `data/eval/judge-m5e-notes.jsonl` (sha256 `6b25053a2733ec9db2b67a68cad1385837370eda2045f4949cb9c665d48b7c0a`, 30 lignes : 14 `juste`, 12 `partiel`, 4 `faux`, moyenne `1,333`) et `data/eval/judge-m5e-ref-notes.jsonl` (sha256 `94c77c693cbf66bee8e82688271bec3ceef90d295ec5bbbb095206a1e245f284`, 30 lignes : 16 `juste`, 10 `partiel`, 4 `faux`, moyenne `1,400`). Comparaison appariée : 25 notes identiques sur 30, 4 baisses (`m16`, `m19`, `m20`, `m25` : les 3 premières passent de `juste` à `partiel`, `m25` de `partiel` à `faux`), 1 hausse (`m07` : `faux` → `juste`). Couvert par `test_m5e_notes_figees` (`tests/test_workflow_judge_probe.py`).
- **Analyse de la 1re décision `evaluer` (H2) :** sur les traces appariées des runs `49625494974` (`fusion`) et `49628970257` (`aucune`), la 1re décision `evaluer` est 13 fois `assez` dans les deux runs, 14 fois `chercher` dans les deux, 3 fois `chercher` → `assez` (`m16`, `m19`, `m20`, les 3 passant de `juste` à `partiel`), et 0 fois `assez` → `chercher`.
- **Politique `fusion-2` (décidée par Mathis le 16/12 ; le projet présentera 3 résultats : `evaluer-m5`, `fusion` et `fusion-2`) :**
  - `agent/config.py` : `POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5", "fusion", "fusion-2")`.
  - `agent/graph.py` : `fusionne = politique == "fusion" or (politique == "fusion-2" and state["tours"] >= 1)` dans `evaluer`. Au 1er appel `evaluer` (`tours == 0`), prompt `sys-eval` et chemin strictement identiques à `aucune` (pas d'élagage `pert-08`, passage par `repondre` si `assez`) ; seul le 2e appel `evaluer` (`tours >= 1`) active le prompt fusionné `sys-eval-fusion` et peut répondre directement (`repondu=True`, validation via `_valider_sources`, repli `repli_fusion` conservé). R1 (`route_after_recuperer`) appliqué dès `tours >= max_tours`.
  - `.github/workflows/agent-run.yml` : option `fusion-2` ajoutée à `inputs.politique` et nom d'artefact prioritaire `agent-run-results-m3-fusion-2` si `questions == 'data/questions-m3.json'` et `politique == 'fusion-2'`.
- **Hypothèses H3 à H5 :**
  - **H3 :** sous `fusion-2`, le 1er prompt `evaluer` est identique octet pour octet à celui de `aucune` (`test_fusion2_premier_evaluer_identique_aucune`). Le run Actions relira dans le cache LLM le plus récent de `m5e-fusion` (`llm-Linux-dcd38ee3…-49628970257`, via `restore-keys: llm-${{ runner.os }}-` verrouillé par `test_workflow_agent_run_cache_llm_repli`) les 30 `planifier` et les 30 premiers `evaluer` du run de référence `49628970257` pour une comparaison appariée sans nouveau run de référence.
  - **H4 :** gain attendu d'environ −25,7 % (estimé sur les traces du run de référence : 12 questions finissent leur 2e `evaluer` sur `assez` sans `repondre`, les questions à 3 `evaluer` perdent le 3e par R1, +40 tokens par 2e `evaluer` fusionné ; mesure réelle attendue au run).
  - **H5 :** au plus 4 appels par question (`planifier`, 2 `evaluer`, 1 `repondre`), sous `MAX_CALLS_PER_QUESTION = 5` (`test_fusion2_chemins`).
- **Tests (`tests/test_agent_graph.py`, `tests/test_workflows.py`, `tests/test_workflow_judge_probe.py`) :** `test_m5e_notes_figees`, `test_fusion2_premier_evaluer_identique_aucune`, `test_fusion2_chemins`, `test_fusion2_repli_vers_repondre`, `test_workflow_agent_run_politique`.

### M5e4 — Snapshot `fusion-2` et ajout de `m5e2` dans `judge-probe` (local, 0 appel API)

- **Run `agent-run.yml` `49840083262` (16/12, `m5e-fusion`, `politique=fusion-2`, `questions=data/questions-m3.json`) :** 30/30 questions, 28 appels réels, 76 lectures du cache, 0 erreur.
- **Mesures appariées vs référence `49628970257` (`aucune`) :**
  - les 30 `planifier` et les 30 premiers `evaluer` viennent du cache du run de référence (`from_cache`, 30/30 chacun) ; tokens de référence repris par empreinte de prompt, 0 trace sans origine ;
  - total : **208 083** tokens de prompt (`planifier` 2 413, `evaluer` 146 097 en 47 appels, `repondre` 59 573 en 19 appels) contre 274 025 en référence, soit **−24,1 %** (estimation H4 : −25,7 %) ;
  - chemins : 13 `planifier, evaluer, repondre`, 11 réponses fusionnées au 2e `evaluer`, 6 `planifier, evaluer, evaluer, repondre` ; 0 `repli_fusion`, 0 `parse_error`, 0 source invalide ;
  - ancres couvertes : 14/30 contre 15/30 en référence (perdue : `m25` ; aucune gagnée) ; 13 réponses identiques au texte de référence (~17 nouveaux appels attendus au juge).
- **Snapshot figé :** `data/eval/m5e2-answers.jsonl` (30 lignes, sha256 `ead5e11063a1ba4e2d419194345808399f46f011ec7ff46983feeb268153ae04`).
- **`.github/workflows/judge-probe.yml` :** ajout du choix `m5e2` dans `inputs.jeu` (`options: [m2, m3, m5d, m5d-ref, m5e, m5e-ref, m5e2]`, défaut `m2` inchangé), sans autre modification. Couvert par `test_workflow_judge_probe_entree_jeu` et `test_m5e2_answers_fige` (`tests/test_workflow_judge_probe.py`).

### M5e5 — Clôture (local, 0 appel API)

- **Notes `fusion-2` figées (H1) :** run `judge-probe.yml` `49847272494` (`jeu=m5e2`), figé dans `data/eval/judge-m5e2-notes.jsonl` (sha256 `960b13f044d3ea35331f55ab7d7e521643a1d5496265330bef6e014008d7220c`, 30 lignes, 30 notes non nulles, 15 lues dans le cache du juge : 16 `juste`, 10 `partiel`, 4 `faux`, moyenne `1,400`). Comparaison appariée contre `data/eval/judge-m5e-ref-notes.jsonl` (`49761904471`, 16 `juste`, 10 `partiel`, 4 `faux`, moyenne `1,400`) : 28 notes identiques sur 30, 1 baisse (`m25` : `partiel` → `faux`), 1 hausse (`m07` : `faux` → `partiel`). Couvert par `test_m5e2_notes_figees` (`tests/test_workflow_judge_probe.py`).
- **Clôture de M5 — 3 résultats à égalité (décision de Mathis du 16/12) :**

```
politique    mécanisme                                         tokens de prompt   notes identiques   baisses / hausses   note moyenne (référence)
evaluer-m5   pert-08 au 1er evaluer + suppression du 3e evaluer     −14,0 %          28 / 30              2 / 0              1,333 (1,400)
fusion       evaluer rédige la réponse dès qu'il dit « assez »      −43,7 %          25 / 30              4 / 1              1,333 (1,400)
fusion-2     idem, mais seulement au 2e evaluer                     −24,1 %          28 / 30              1 / 1              1,400 (1,400)
```

- **Références appariées :** `evaluer-m5` contre le run `48791250354` (`data/eval/judge-m5d-ref-notes.jsonl`) ; `fusion` et `fusion-2` contre le run `49628970257` (`data/eval/judge-m5e-ref-notes.jsonl`).
- **Lecture :** `fusion-2` garde la qualité, `fusion` montre le coût d'une réponse trop précoce au 1er `evaluer`, et la question `m25` baisse dans les 3 politiques (question la plus fragile du jeu).
- **Prochaine étape :** PR `m5e-fusion` → `main`, puis conception du site M6 avec Mathis.
