# Spécification M6 — Site statique & observabilité

## 0. Langfuse (sonde LF0)

**But :** vérifier, avant d'écrire l'exporteur complet, l'envoi d'une trace d'agent déjà enregistrée vers Langfuse Cloud (projet EU) sans aucun appel au LLM, avec observation `generation`, score du juge, statut public et relecture par l'API.

### Hypothèses et preuves

• **H1 (SDK `langfuse==5.3.0`, licence MIT, Python `>=3.11,<4`) :** `Langfuse(public_key=..., secret_key=..., base_url=...)` ; `start_observation(*, name, as_type="generation", input, output, metadata, model, usage_details, ...)` ; sur l'observation : `score_trace(*, name, value, data_type, comment)`, `set_trace_as_public()`, `end()` ; `propagate_attributes(*, trace_name, tags, metadata, ...)` ; `get_trace_url(*, trace_id)`, `auth_check()`, `flush()` ; relecture via `api.observations.get_many(trace_id=...)` et `api.scores.get_many(...)`. Preuve unitaire : `test_langfuse_probe_construit_trace` (`FakeClient`, `check.sh`) ; preuve réelle : run Actions `langfuse-probe.yml`.

• **H2 (dates) :** le SDK ne fixe pas la date de début d'une observation et nos traces d'agent ne portent pas d'horodatage (`from_cache, node, parse_error, prompt, qid, response, segments, sources_invalides, usage`). Les traces apparaissent à la date de l'export ; l'identifiant du run d'origine est placé dans `metadata.run_agent`.

• **H3 (coût) :** offre Hobby (lue le 18/12) : 50 000 unités par mois, 30 jours de données visibles (trace, observation et score comptent chacun pour 1 unité ; la sonde consomme environ 3 unités).

• **H4 (poids) :** `langfuse==5.3.0` (23 Mo, 13 paquets) est isolé dans le groupe `obs` de `pyproject.toml`, installé uniquement dans Actions (`--group obs`), sans modifier le `.venv` local (75 Mo). Couvert par `test_obs_hors_sync_local`.

• **H5 (secrets) :** `LANGFUSE_PUBLIC_KEY` et `LANGFUSE_SECRET_KEY` sont injectés uniquement dans l'`env` du pas de sonde du workflow ; `LANGFUSE_BASE_URL=https://cloud.langfuse.com` (EU) est en clair. Couvert par `test_workflow_langfuse_probe`.

• **H6 (délai d'ingestion) :** inconnu avant exécution réelle ; la relecture réessaie jusqu'à 12 fois espacées de 10 s (`verifier_relecture`). Couvert par `test_langfuse_probe_relecture_reessaie`.

### Fichiers et tests

• `pyproject.toml` (`[dependency-groups] obs = ["langfuse==5.3.0"]`), `uv.lock`.

• `lab/langfuse_probe.py` : `charger_trace_agent`, `envoyer_trace`, `verifier_relecture`, `main` (lit `tests/fixtures/m3-traces-mini/m09-5.json` et la note `m09` de `data/eval/judge-m3-notes.jsonl`, écrit `results/langfuse-probe/summary.json`). Import `langfuse` strictement hors niveau module.

• `.github/workflows/langfuse-probe.yml` : `workflow_dispatch` seul, `permissions: contents: read`, `timeout-minutes: 10`, `uv sync --group dev --group obs`, artefact `langfuse-probe` (`if: always()`), aucun cache.

• Tests (`check.sh`, sans réseau ni paquet `langfuse`) : `test_langfuse_probe_construit_trace`, `test_langfuse_probe_relecture_reessaie`, `test_langfuse_probe_trace_invalide`, `test_obs_hors_sync_local` (`tests/test_langfuse_probe.py`) et `test_workflow_langfuse_probe` (`tests/test_workflow_langfuse_probe.py`).
