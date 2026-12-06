# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-07 (session Architecture : notation M4c1 terminée).



## 1. Ce qui s'est passé

• **Notation M4c1 dans Actions (lancée par Mathis) :** 4 passages `ablation-judge.yml` `max_calls=314` sur `m4-ablations` : `47662723641` (16 couples notés), `47707485824` (157), `47710578637` (329), `47713262991` (345, code `0`). Contrôle `require_zero_calls=true` : run `47716062743` vert, `calls_made=0`, 345 notes du cache.

• **Aucun fichier de code modifié.** Seuls `docs/STATE.md` et `docs/HANDOFF_TRANSITION.md` mis à jour.



## 2. Découvertes

• **Saturation du juge selon l'heure :** taux de refus 503 (serveur surchargé) de 70 % au passage 1 (après-midi, 47 sur 67), puis 27 % (49 sur 180), 12 % (21 sur 175) et 6 % (1 sur 16) en soirée ; 0 erreur 429 (quota) ; 100 % des réponses 200 lisibles. Débit utile : ~130 à 150 notes par passage de 11 min.

• **Notes (345 couples) :** 148 `juste`, 96 `partiel`, 101 `faux`. Bruit 34/15/11, groupe 18/13/29, chunk 96/68/61. Référence stable (M3 = `rep-1` = `rep-2`) pour 25 questions sur 30 ; 6 à 11 variantes « un chunk retiré » par question.

• **Conservation des notes :** uniquement dans l'artefact du run `47716062743` et le cache Actions (expiration après 7 jours sans usage) ; à versionner dans `data/eval/` avant M4c2.



## 3. Points en suspens

• **Ticket M4c2 :** à cadrer avec Mathis (versionnement des notes, importance par chunk vs bruit, distracteurs).

• **Tâches manuelles :** voir `docs/STATE.md` §4.
