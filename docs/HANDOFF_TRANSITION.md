# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-06 (session Architecture : M4a+M4b fusionnés, M4b exécuté dans Actions).



## 1. Ce qui s'est passé

• **Revue et fusion :** tickets M4a (moteur `lab/ablation.py`) et M4b (`.github/workflows/ablation-run.yml`) relus (`git diff` + `check.sh` vert, 326 passed), YAML validé par Mathis, PR #13 fusionnée (`8ebcc7d`) — fusion nécessaire car `workflow_dispatch` exige le fichier sur `main`.

• **4 lancements Actions (accord explicite à chaque fois) :** `47578428845` (bruit+groupe, 120 appels), `47579715283` (chunk, 164 appels dont 2 réessais, 162/225, code 3), `47653629674` (chunk, 63 appels, 225/225), `47655019045` (contrôle 3 niveaux, 0 appel). Total : 347 appels agent pour 345 variantes, ~1 041 000 tokens d'entrée réels.

• **Livrable :** artefact `ablation-results` du run `47655019045` = `ablation-answers.jsonl` (345 lignes, 30 questions, 200 Ko) + `summary.json`. Non versionné dans le dépôt.



## 2. Découvertes

• **Bruit fort à température 0 :** `rep-1` et `rep-2` ont le même payload HTTP (seule la clé de cache diffère, test `test_repetition_change_cle_pas_le_payload`) mais le texte n'est identique que pour 5 questions sur 30 (similarité médiane 0,77, min 0,07 ; sources identiques 21/30). L'effet d'un retrait de chunk ne compte que s'il dépasse ce bruit, mesuré par les notes du juge.

• **3e échantillon gratuit :** la réponse M3 d'origine (`data/eval/m3-answers.jsonl`, même prompt figé) peut servir de 3e répétition pour estimer le bruit, sans appel supplémentaire — à vérifier par sonde (identité du prompt déjà prouvée par `prompt_sha256`).

• **Cadence réelle :** ~12 variantes/min (latence), pas 15 ; prévoir ~160 appels par lancement de 13 min.

• **1 réponse illisible en JSON :** `m21` / `sans-chunk-fixed-1600-0034` (`parse_error: true`, texte brut conservé).



## 3. Points en suspens

• **M4c (prochaine session) :** sonde de cadrage (lecture de l'artefact, réutilisation de `lab/judge_probe.py`, coût ≤ 345 appels juge à 25 rpm ≈ 2 lancements), puis ticket : notes du juge, importance par chunk vs bruit, taux de validation des distracteurs.

• **Décision ouverte :** versionner `ablation-answers.jsonl` dans `data/eval/` (200 Ko) ou le télécharger depuis l'artefact (expire à 90 jours).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
