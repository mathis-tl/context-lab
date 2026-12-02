# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin de `M1b3-C` : option C mesurée pour `gemma`, décision A de Mathis : `gemma` seul).



## 1. Ce qui s'est passé

• **Commits sur `m1-rag` (poussés) :** `4009d97` (code, tests, workflow `option-c-eval.yml`) et `aa3d114` (docs). PR #3 (workflow seul, branche `option-c-workflow`) fusionné par Mathis dans `main` (`10c1f96`). GitHub a mis environ 2 minutes à enregistrer le workflow après la fusion.

• **Run `gemma` (`46934188979`, vert, 99 s, 0 appel API) :** `recall@5` du modèle seul sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), **0,875 (`fixed-1600`)**, 0,725 (`structure`). Référence MiniLM avec fenêtres : 0,375, 0,500, 0,525, 0,500. `fixed-1600` : intervalle bootstrap à 95 % [0,750 ; 0,975]. Questions simples 23/25 et multi 12/15 en `fixed-1600`. Tokens donnés à l'agent (k = 5) : 522, 1 055, 2 105, 828 (`fixed-400`, `fixed-800`, `fixed-1600`, `structure`). Tests réels R-C1 à R-C4 verts.

• **Mots (TF-IDF) et mélange 0,5 avec `gemma` :** mots seuls 21, 21, 25, 23 questions sur 40 ; mélange 25, 26, 32, 26, donc inférieur au modèle seul (26, 27, 35, 29). Mélange non retenu.

• **Run `e5` (`46934421970`) :** annulé à la limite de 15 minutes. Tests réels passés en 7 min 39 s, évaluation coupée après 7 min 26 s. **Aucun résultat `e5`.**

• **Décision A (Mathis, 02/12) :** `gemma` seul sans mots devient le modèle de recherche de M1. `e5` n'est pas mesuré.



## 2. Points en suspens

• **Bascule non codée :** `EMBEDDING_MODEL` et le pipeline `embed-eval` (fenêtres, `store.py`, `eval_retrieval.py`) utilisent encore MiniLM. Un ticket doit brancher `gemma` (chunk entier, préfixes, 768 dim) dans l'index `sqlite-vec`.

• **Défaut du workflow `option-c-eval.yml` :** les vecteurs en cache ne sont enregistrés qu'à la fin d'un run réussi ; un run annulé perd tout (contredit la contrainte 4 de reprise). À corriger, ainsi que le garde-fou de durée qui mesure seulement les 32 premiers textes.

• **Licence du modèle `gemma` :** à vérifier avant publication du dépôt public.

• **Marge statistique :** 40 questions, une question = 2,5 points ; seul l'écart de `fixed-1600` aux autres variantes est net, pas celui entre `fixed-400`, `fixed-800` et `structure`.

• **Choix de la taille de chunk :** non tranché (`fixed-1600` 0,875 pour 2 105 tokens, `structure` 0,725 pour 828 tokens) ; à arbitrer par la courbe qualité / tokens de M5.

• **Hygiène :** URL du PDF IFAB dans `data/corpus/SOURCE.md`, clé de test du 27/11 à vérifier révoquée, relancer `quota-probe` depuis `main`. Branche distante `option-c-workflow` à supprimer si Mathis le souhaite.
