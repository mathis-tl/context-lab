# Spécification M5 — Politiques de contexte (`repondre`)

Statut : **M5a implémenté en local (0 appel API)** sur la branche `m5-politiques` (code, workflows et tests prêts ; exécution GitHub Actions en attente d'accord).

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
