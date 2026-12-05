# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Exécution : M4a livré localement).



## 1. Ce qui s'est passé

• **Moteur d'ablation (`lab/ablation.py`) :** livré avec `freeze_contexts`, `rebuild_segments`, `build_variants`, `run_ablation` et la CLI `freeze` / `run`, avec 0 appel réseau.

• **Préparation client et graphe (`agent/llm.py`, `agent/graph.py`) :** ajout de `repetition` (> 0) dans `build_llm_params` sans modifier le payload HTTP ; extraction de `chunk_segment(c)` utilisée par `_context_segments` et `rebuild_segments`.

• **Contextes figés (`data/eval/m3-repondre-contexts.json`) :** générés depuis `.agent-work/m3-traces` (30 questions, 60 455 octets avec indentation JSON, SHA-256 vérifié 30/30).

• **Vérifications :** 11 tests ajoutés dans `tests/test_ablation.py` ; `bash .claude/check.sh` vert (`319 passed, 4 skipped`, `code_map.py --check` OK, 11 notes Obsidian synchronisées).



## 2. Découvertes

• **Cache partagé entre répétitions :** `CachedLLMClient` charge le cache en mémoire à l'initialisation ; partager le dict `cache`, `_last_real_call` et le budget restant entre les clients (`repetition` 0, 1, 2) évite d'écraser les entrées disque des autres répétitions et respecte le plafond global `--max-calls`.

• **Taille du snapshot figé :** `60 455` octets (`59 Ko`) avec indentation JSON (`indent=2`), contre ~42 Ko en JSON compact.



## 3. Points en suspens

• **Revue M4a & commit (Opus) :** valider `git diff` sur `m4-ablations` puis préparer M4b (`ablation-run.yml`, accord visuel de Mathis requis).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
