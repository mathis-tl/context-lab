# Spécification M4 — Ablations de contexte

Statut : M4a et M4b fusionnés (PR #13, `8ebcc7d`) et exécutés dans Actions les 05-06/12 : 345 variantes sur 345, 347 appels agent réels. M4c1 fusionné (PR #14, `03f1d4f`) et exécuté dans Actions : 345 notes sur 345 versionnées dans `data/eval/m4-ablation-notes.jsonl`. M4c2 implémenté en local (0 appel API) : calcul d'importance par chunk, comparaison au bruit et validation des distracteurs.

## M4a — Moteur d'ablation de l'étape `repondre`

### 1. But

Rejouer hors graphe le prompt figé de l'étape `repondre` des 30 questions M3 en retirant des parties du contexte (aucun retrait pour mesurer le bruit de répétition, retrait par groupe, puis retrait chunk par chunk), afin de mesurer ensuite en M4c avec le juge calibré quelles parties du contexte contribuent réellement à la qualité des réponses.

### 2. Fichiers

- `agent/llm.py` : `build_llm_params(config)` ajoute `params["repetition"] = int(config["repetition"])` uniquement si `(config.get("repetition") or 0) > 0`, sans modifier le payload HTTP dans `_call_real_with_retry`.
- `agent/graph.py` : fonction publique `chunk_segment(c)` extraite de `_context_segments(state)` avec le format `[Chunk {id} | pages {page_start}-{page_end}]\n{text}\n\n`, type `"chunk"`, id `"chunk-{id}"`, source `"{id}"`.
- `lab/ablation.py` : moteur et CLI d'ablation (`freeze` et `run`).
- `data/eval/m3-repondre-contexts.json` : snapshot figé des 30 contextes `repondre` du run M3 `47568637494` (`60 455` octets, textes conservés uniquement pour les segments non-`chunk`, avec `prompt_sha256`).
- `tests/test_ablation.py` : 11 tests unitaires locaux sans réseau (`FakeLLM` et transport `send` injecté).

### 3. Contrat du moteur (`lab/ablation.py`)

- `freeze_contexts(traces_dir, questions_path)` : sélectionne l'unique trace `node == "repondre"` pour chaque question dans l'ordre de `data/questions-m3.json` (`ValueError` citant le `qid` si 0 ou `>= 2`), conserve les textes des seuls segments non-`chunk`, et calcule `prompt_sha256`.
- `rebuild_segments(entry, chunks_by_id)` : reconstruit chaque segment `chunk` via `chunk_segment` et les autres via `make_segment`.
- `build_variants(qid, segments)` : produit dans l'ordre `rep-1`, `rep-2` (niveau `bruit`, prompt complet, `repetition` 1 et 2), `sans-chunks`, `sans-historique` (niveau `groupe`, `repetition` 0), puis `sans-chunk-<chunk_id>` dans l'ordre du contexte (niveau `chunk`, `repetition` 0). Total mesuré sur les 30 contextes M3 : `345` variantes (`60` bruit, `60` groupe, `225` chunk).
- `run_ablation(...)` : vérifie le SHA-256 des 30 prompts reconstruits avant tout appel (`ValueError` sinon) ; ordonne les variantes par niveau (`bruit`, puis `groupe`, puis `chunk`) puis par `qid` ; compte les variantes absentes du cache via `compute_llm_cache_key` ; affiche le plan (`print_budget_plan`) et refuse (`code 2`, 0 appel) si `check_llm_budget` échoue ; instancie un `CachedLLMClient` par valeur de `repetition` partageant le même cache disque et un plafond global d'appels ; extrait `reponse`/`sources` via `parse_json_tolerant` sans 2e essai JSON (`parse_error: true` + texte brut sinon) ; écrit `ablation-answers.jsonl` et `summary.json` même en cas d'arrêt (`code 0` fini, `2` budget refusé, `3` sur `DeadlineReached`/`MaxCallsReached`).
- CLI : `python -m lab.ablation freeze --traces DIR --out PATH` (refuse d'écraser avec code `1`) et `python -m lab.ablation run --max-calls N --deadline-seconds S --out DIR [--cache PATH] [--niveaux bruit,groupe,chunk]` (défauts : `--max-calls 200`, `--deadline-seconds 780`, `--out results/ablation`, `--cache .cache/ablation-llm.json`, contextes `data/eval/m3-repondre-contexts.json`).

## M4b — Workflow manuel `ablation-run.yml`

### 1. Fichiers et environnement

- `.github/workflows/ablation-run.yml` : job `ablation-run` (`ubuntu-latest`, `timeout-minutes: 15`, `permissions: contents: read`), installation `--group dev` uniquement (sans `fastembed` ni groupe `embed`).
- `tests/test_workflow_ablation.py` : 7 tests locaux de structure, secrets, cache cumulatif, passage des entrées par `env` et couverture des volumes `120` / `225`.
- Cache LLM cumulatif `.cache/ablation-llm.json` via `actions/cache/restore@v4` et `actions/cache/save@v4` (`if: ${{ always() }}`), clé `ablation-llm-${{ runner.os }}-${{ hashFiles('lab/ablation.py', 'agent/config.py', 'agent/llm.py', 'data/eval/m3-repondre-contexts.json', 'data/corpus/pages.jsonl') }}-${{ github.run_id }}` et `restore-keys` par préfixe.
- Secret `GEMINI_API_KEY` limité à l'environnement du seul pas « Lancer l'ablation » ; artefact `ablation-results` publié sur `results/ablation/`.

### 2. Entrées `workflow_dispatch`

- `niveaux` (`choice`, défaut `"bruit,groupe"`, options `["bruit,groupe", "chunk", "bruit,groupe,chunk"]`)
- `max_calls` (`string`, défaut `"120"`)
- `deadline_seconds` (`string`, défaut `"780"`)
- `require_zero_calls` (`boolean`, défaut `false`) : fait échouer le pas de résumé si `calls_made != 0` ou `summary.json` absent.

### 3. Codes de sortie et séquence de lancement prévue

- Codes de sortie du pas « Lancer l'ablation » : `0` (terminé) et `3` (arrêt partiel borné sur échéance ou plafond, reprise au lancement suivant) → pas vert ; tout autre code (dont `2`, budget refusé) → échec du workflow.
- Séquence de 4 lancements manuels sur accord explicite :
  1. `niveaux=bruit,groupe`, `max_calls=120` → 120 appels (~8 min), code `0`.
  2. `niveaux=chunk`, `max_calls=225` → ~195 appels max (cadence 15 rpm sur 780 s), code `3` attendu.
  3. `niveaux=chunk`, `max_calls=225` → reste (~30 appels), code `0`.
  4. `niveaux=bruit,groupe,chunk`, `max_calls=345`, `require_zero_calls=true` → 0 appel, artefact complet de 345 lignes.

### 4. Résultats (05-06/12)

- Lancement 1 `47578428845` (`bruit,groupe`) : 120 appels, 120 variantes, 313 012 tokens d'entrée / 13 753 de sortie, code `0`.
- Lancement 2 `47579715283` (`chunk`) : 164 appels (2 réessais), 162 variantes sur 225, code `3` (échéance). Cadence réelle ~12 variantes/min, inférieure aux 15 rpm théoriques (latence des réponses).
- Lancement 3 `47653629674` (`chunk`) : 63 appels, 162 hits cache, 225 sur 225, code `0`.
- Contrôle `47655019045` (3 niveaux, `require_zero_calls=true`) : 0 appel, 345 hits cache, artefact `ablation-results` complet (345 lignes, 30 questions, 200 Ko) ; 1 `parse_error` (`m21`, `sans-chunk-fixed-1600-0034`).
- Bruit de répétition (`rep-1` vs `rep-2`, même payload, température 0) : texte identique 5/30, similarité `difflib` médiane 0,77 (min 0,07), sources identiques 21/30. Variante `sans-chunks` : 0 source citée pour 28/30.

## M4c — Notation par le juge

### 1. But et données figées

Noter par le juge calibré (`gemma-4-26b-a4b-it`, prompt `v0-min`) les 345 réponses d'ablation M4b (`data/eval/m4-ablation-answers.jsonl`, SHA-256 `2a8faee66e9badfa593d8c6747f4646ac29a078fb56c751157acc76670d0038f`, 345 couples `(qid, variante)` distincts, 1 `parse_error`) afin de mesurer en M4c2 l'effet de chaque retrait par rapport au bruit de répétition.

### 2. Contrat du module (`lab/ablation_judge.py`)

- Réutilisation de `lab.judge_probe` sans duplication (`JUDGE_PROMPT_VERSION`, `build_judge_config`, `build_judge_prompt`, `parse_note`, `make_recording_send`, `_sanitize_text`).
- Chargement et validation : lit toutes les lignes de `data/eval/m4-ablation-answers.jsonl`, lève `ValueError` si un `qid` est absent de `data/questions-m3.json` ou si un couple `(qid, variante)` est dupliqué ; traite les lignes dans l'ordre `bruit` → `groupe` → `chunk`, puis `qid`, puis ordre du fichier.
- Déduplication et budget : construit `build_judge_prompt(question, str(row["reponse"]))` (y compris pour `parse_error: true`, qui conserve le texte brut), déduplique par clé de cache (`314` prompts distincts sur 345 lignes), calcule `estimated_tokens = somme(caractères des prompts distincts non cachés) // 4`, affiche le plan et refuse avec le code `2` (0 appel, aucun fichier écrit) si `check_llm_budget(calls, max_calls)` échoue.
- Sorties dans `results/ablation-judge/` :
  - `notes.jsonl` : une ligne par couple traité (`qid`, `variante`, `niveau`, `note`, `justification`, `texte_brut` borné à 500 caractères et masqué, `from_cache`) ou sur `LLMCallError` (`qid`, `variante`, `niveau`, `note: null`, `echec: "<classe> <status>"`) avec arrêt sur 404 ;
  - `calls.jsonl` : journal par tentative HTTP sans secret ni corps complet ;
  - `summary.json` (écrit même sur arrêt) : `couples_total`, `couples_notes`, `couples_en_echec`, `couples_restants`, `prompts_distincts`, `notes`, `notes_par_niveau`, `tokens`, `calls_made`, `cache_hits`, `prompt_version`.
- Codes de sortie : `0` (terminé ou 404), `2` (budget refusé), `3` (échéance ou plafond atteint).
- CLI : `python -m lab.ablation_judge --max-calls N --deadline-seconds S --out DIR [--cache PATH] [--model ID] [--answers PATH] [--questions PATH]` (défauts : `model=gemma-4-26b-a4b-it`, `max_calls=200`, `deadline_seconds=660.0`, `out=results/ablation-judge`, `cache=.cache/judge-m4.json`).

### 3. Workflow manuel (`.github/workflows/ablation-judge.yml`)

- Job `ablation-judge` (`ubuntu-latest`, `timeout-minutes: 15`, `permissions: contents: read`, `--group dev` uniquement, sans `fastembed`), entrée `workflow_dispatch` : `max_calls` (défaut `"314"`, égal aux prompts juge distincts car `check_llm_budget` refuse si appels prévus > plafond), `deadline_seconds` (défaut `"660"`), `require_zero_calls` (défaut `false`).
- Cache dédié `.cache/judge-m4.json` (le cache M3 est isolé sur `refs/heads/m3-evals`) avec clé `judge-m4-${{ runner.os }}-${{ hashFiles('lab/ablation_judge.py', 'lab/judge_probe.py', 'data/eval/m4-ablation-answers.jsonl', 'data/questions-m3.json') }}-${{ github.run_id }}` et `restore-keys` associées ; secret `GEMINI_API_KEY` restreint au seul pas « Lancer le juge » ; entrées passées par `env` ; codes `0` et `3` acceptés ; artefact `ablation-judge-results`.
- Séquence de lancements prévue : `max_calls=314` (arrêt propre à l'échéance de 660 s, code `3`, ≤ ~275 appels à 25 req/min), puis `max_calls=314` pour le reste (code `0`), puis contrôle `require_zero_calls=true` (0 appel, 345 notes).
- Tests locaux sans réseau : `tests/test_ablation_judge.py` (9 tests) et `tests/test_workflow_ablation_judge.py` (7 tests).

### 4. Résultats

- 4 passages dans Actions (`47662723641`, `47707485824`, `47710578637`, `47713262991`) : 345 couples notés sur 345 (0 en échec).
- Contrôle de reprise `47716062743` (`require_zero_calls=true`) vert : `calls_made=0`, 345 notes issues du cache.
- Répartition globale (345) : `148` juste, `96` partiel, `101` faux (`bruit` 34/15/11, `groupe` 18/13/29, `chunk` 96/68/61).
- Notes versionnées dans `data/eval/m4-ablation-notes.jsonl` (345 lignes, SHA-256 `60cbd9a63ddc314f732704fe81b2d022464c39395a6b11df54d1870d8eabc481`).

## M4c2 — Importance par chunk

### 1. Définitions et contrat (`lab/ablation_report.py`)

- Rang des notes : `faux = 0`, `partiel = 1`, `juste = 2` ; `delta = rang(variante) - rang(référence M3)`.
- Question **stable** : `note M3 == rep-1 == rep-2` ; statut d'une variante `chunk` : `non_concluant` sur question instable, sinon `utile` (`delta < 0`), `neutre` (`delta == 0`) ou `genant` (`delta > 0`).
- `compute_chunk_importance(notes_path, answers_path, m3_notes_path, questions_path)` valide tous les couples et lève `ValueError` (en citant le couple ou le `qid`) sur doublon, note nulle/absente/hors barème, réponse sans note, `qid` sans note M3 ou champ `retires` incohérent.
- Sortie structurée à 4 clés : `questions` (ordre `questions-m3.json`), `chunks` (tri alphabétique par `chunk_id`, `tokens` = max observé), `bruit` (`questions_instables`, `rep_vs_m3`, `taux_changement_aleatoire_estime` = `(hausses_chunk_stables + baisses_distracteurs_stables) / retraits_chunk_stables` arrondi à 4 décimales) et `resume` (`chunk_stables`, `chunk_toutes`, `groupe_stables`, `distracteurs`, `tokens_chunks_stables`).
- CLI : `python -m lab.ablation_report --out PATH` (défaut `data/eval/m4-chunk-importance.json`, options `--notes`, `--answers`, `--m3-notes`, `--questions`, `--force`), refuse d'écraser un fichier existant (code `1`) sans `--force`.
- Tests locaux sans réseau (`tests/test_ablation_report.py`, 7 tests dans `.claude/check.sh`).

### 2. Chiffres mesurés (`data/eval/m4-chunk-importance.json`)

- Stabilité de la référence : **25** questions stables sur 30 ; 5 instables (`m01`, `m13`, `m18`, `m22`, `m23`) ; sur les 60 répétitions (`rep-1`, `rep-2`) face à M3 : `5` baisses, `53` égales, `2` hausses.
- Effet par chunk (187 retraits sur questions stables) : **`38` utiles**, **`144` neutres**, **`5` gênants** (`tokens_chunks_stables` : `74 651` au total, `15 141` utiles, `57 461` neutres, `2 049` gênants). Sans filtre de stabilité (225 retraits) : `62` baisses, `157` égales, `6` hausses ; `47` `chunk_id` distincts, tokens par retrait dans `[62, 411]`.
- Groupes sur questions stables : `sans-chunks` = `16` baisses / `9` égales / `0` hausse ; `sans-historique` = `1` baisse / `24` égales / `0` hausse.
- Distracteurs (15 questions) : `1` `stable_baisse`, `12` `stable_egal`, `2` `instable_egal` (autres cas `0`).
- Bruit aléatoire estimé sur les retraits stables : `(5 + 1) / 187 = 0,0321` (`3,21 %`).
