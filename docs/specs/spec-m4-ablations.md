# Spécification M4 — Ablations de contexte

Statut : M4a implémenté localement le 2026-12-05 (moteur `lab/ablation.py`, contextes figés `data/eval/m3-repondre-contexts.json`, 11 tests unitaires sans réseau). Aucun appel API lancé.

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
