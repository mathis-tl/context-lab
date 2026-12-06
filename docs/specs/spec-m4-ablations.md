# Spécification M4 — Ablations de contexte

Statut : M4a et M4b fusionnés (PR #13, `8ebcc7d`) et exécutés dans Actions les 05-06/12 : 345 variantes sur 345, 347 appels agent réels (voir « M4b — Résultats »). M4c à faire.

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
