# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin de `M1b4` et `M1b5` : gemma branché, reprise sans perte, validés dans Actions, commit `718708e`).



## 1. Ce qui s'est passé

• **Commits sur `m1-rag` (poussés) :** `4009d97` (code, tests, workflow `option-c-eval.yml`) et `aa3d114` (docs). PR #3 (workflow seul, branche `option-c-workflow`) fusionné par Mathis dans `main` (`10c1f96`). GitHub a mis environ 2 minutes à enregistrer le workflow après la fusion.

• **Run `gemma` (`46934188979`, vert, 99 s, 0 appel API) :** `recall@5` du modèle seul sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), **0,875 (`fixed-1600`)**, 0,725 (`structure`). Référence MiniLM avec fenêtres : 0,375, 0,500, 0,525, 0,500. `fixed-1600` : intervalle bootstrap à 95 % [0,750 ; 0,975]. Questions simples 23/25 et multi 12/15 en `fixed-1600`. Tokens donnés à l'agent (k = 5) : 522, 1 055, 2 105, 828 (`fixed-400`, `fixed-800`, `fixed-1600`, `structure`). Tests réels R-C1 à R-C4 verts.

• **Mots (TF-IDF) et mélange 0,5 avec `gemma` :** mots seuls 21, 21, 25, 23 questions sur 40 ; mélange 25, 26, 32, 26, donc inférieur au modèle seul (26, 27, 35, 29). Mélange non retenu.

• **Run `e5` (`46934421970`) :** annulé à la limite de 15 minutes. Tests réels passés en 7 min 39 s, évaluation coupée après 7 min 26 s. **Aucun résultat `e5`.**

• **Décision A (Mathis, 02/12) :** `gemma` seul sans mots devient le modèle de recherche de M1. `e5` n'est pas mesuré.



## 2. Points en suspens

• **M1b4 et M1b5 (commit `718708e` sur `m1-rag`, poussé) :** gemma remplace MiniLM (`rag/config.py`, `eval_retrieval.py`, empreinte de cache) ; sauvegarde du cache par lot, `--deadline-seconds` 780 s (code 3), garde-fou par caractères (`embeddings.py`, `eval_option_c.py`, deux workflows). `check.sh` vert (`203 passed, 3 skipped`), `.venv` 32 Mo.

• **Preuves Actions :** run 1 `46984583641` (échéance 20 s, code 3 après 256 textes sur 312, cache sauvegardé) puis run 2 `46985891650` (reprise, `fixed-400` 96 calculés / 256 en cache) ; 5 tests réels R-G1 à R-G5 verts dans chaque run ; `recall@5` 0,650 / 0,675 / 0,875 / 0,725 ; run 2 en 7 min 33 s (tests réels 5 min). Poids : `onnx-community/embeddinggemma-300m-ONNX`, non gated.

• **Non vérifié :** `option-c-eval.yml` modifié mais jamais relancé ; taille du cache JSON non lue ; texte des conditions Gemma non relu par l'IA ; compte-rendu bilingue de M1b4 perdu (`TICKET.md` écrasé par M1b5).

• **Marge statistique :** 40 questions, une question = 2,5 points ; seul l'écart de `fixed-1600` aux autres variantes est net, pas celui entre `fixed-400`, `fixed-800` et `structure`.

• **Choix de la taille de chunk :** non tranché (`fixed-1600` 0,875 pour 2 105 tokens, `structure` 0,725 pour 828 tokens) ; à arbitrer par la courbe qualité / tokens de M5.

• **Hygiène :** URL du PDF IFAB dans `data/corpus/SOURCE.md`, clé de test du 27/11 à vérifier révoquée, relancer `quota-probe` depuis `main`. Branche distante `option-c-workflow` à supprimer si Mathis le souhaite.
