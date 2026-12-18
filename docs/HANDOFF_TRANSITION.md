# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-18 (M6-LF1 exportateur Langfuse des 5 runs appariés prêt sur `m6-langfuse`, 0 appel API).



## 1. Ce qui s'est passé

• **Sonde M6-LF0 vérifiée (run `50293678494`) :** l'envoi vers Langfuse Cloud EU a réussi (`usageDetails` `{"input": 4677, "output": 66}` et score `juge = faux` présents dans la trace téléchargée) ; seule la relecture API du script de sonde était fausse.

• **M6-LF1 (exportateur Langfuse) implémenté sans appel réseau :** création de `lab/langfuse_export.py` (`RUNS`, `indexer_tokens`, `preparer_run`, `preparer_tous_runs`, `plan_unites`, `exporter_question`, `main`), du workflow `.github/workflows/langfuse-export.yml` et de 8 tests (`tests/test_langfuse_export.py`, `tests/test_workflow_langfuse_export.py`).

• **Documentation :** `docs/specs/spec-m6-site.md` complétée (§0 noté, §1 LF1 ajouté avec H1–H6 et règle d'envoi unique), `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md` mis à jour.



## 2. Découvertes

• **Résolution des artefacts `gh run download` :** `gh run download <id> -n <nom> -D artefacts/<id>` extrait directement `answers.jsonl` et `traces/` dans `artefacts/<id>/` ; `_resoudre_dossier_run` accepte `<run>/<artefact>/` et `<run>/` en repli.

• **Reprise de tokens et budget Langfuse :** l'indexation croisée par `sha256(prompt + "\x00" + response)` sur les 5 runs résout les appels en cache (`usage: null`) sans conflit (26 conflits avec le prompt seul) vers les totaux attendus (`272 813` / `234 699` / `274 025` / `154 202` / `208 083`, `507` appels, `957` unités).



## 3. Points en suspens

• **Prochaine étape :** revue M6-LF1 par Opus, puis lancement de `langfuse-export.yml` dans Actions après accord de Mathis (**une seule fois** avec `envoyer=true`, car relancer crée des doublons d'observations) et contrôle du statut public d'une trace.

• **M6a en attente :** `.agent-work/TICKET-M6a-en-attente.md`.

• **Tâches manuelles :** voir `docs/STATE.md` §4.
