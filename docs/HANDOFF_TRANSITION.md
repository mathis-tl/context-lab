# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-05 (session Architecture, clôture M3a).



## 1. Ce qui s'est passé

• **Sonde du juge, 3 runs Actions sur les 40 réponses M2 figées :**
  - `47394168571` (04/12) : `gemma-4-31b-it` 10 questions notées sur 40 (18 tentatives sur 28 en 503) ; `gemma-4-26b-it` répond 404 (identifiant faux) ;
  - `47399745046` (04/12) : 31B 12 sur 40 en cumul (86 % de 503) ; `gemma-4-26b-a4b-it` 15 sur 40 avec raisonnement (13,6 s médian, ~509 tokens de raisonnement par note) ;
  - `47538475116` (05/12) : 26B A4B réglé (raisonnement `minimal`, réessais à 1 s) 39 sur 40, JSON lisible 100 %. **Juge retenu.**

• **Code (M3a puis M3a2) sur `m3-evals` :** `lab/judge_probe.py`, workflow `judge-probe.yml`, clés optionnelles `thinking_level` et `retry_backoffs` du client LLM (agent M2 inchangé, testé). PR #10 fusionnée (workflow seul sur `main`).

• **Replis lus dans les docs officielles (04/12) :** GitHub Models retiré, Mistral gratuit sans API, OpenRouter gratuit à 50 requêtes/jour, Cerebras = essai de 30 jours.



## 2. Découvertes

• **Un juge « saturé » peut redevenir utilisable :** le temps perdu venait des attentes avant réessai (5 à 40 s) et du raisonnement, pas du modèle. Les 503 du 26B reviennent en 0,17 s, et des réessais à 1 s suffisent.

• **`thinkingLevel: "minimal"` est accepté par Gemma 4 :** 0 token de raisonnement facturé ; une partie `thought` reste présente dans chaque réponse, sans gêner la lecture de la note.

• **Statut 0 non réessayé :** un délai HTTP dépassé (q03) est classé « inconnue » et la question reste sans note.

• **Le 31B peut épuiser 1 024 tokens de sortie en raisonnement** sans écrire de JSON (q04, run `47399745046`).



## 3. Points en suspens

• **Option (a), nouvelle session :** ticket statut 0 réessayable, puis fichier de calibration humaine à l'aveugle sur les 40 réponses.

• **PR `m3-evals` → `main` :** à ouvrir à la fin de M3.

• **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
