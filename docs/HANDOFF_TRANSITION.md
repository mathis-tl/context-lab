# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-02 (fin de session : `M1b1` commité, troncature découverte, décision B ; prochaine session : spec `M1b2`).



## 1. Ce qui a été livré et vérifié (branche `m1-rag`, non poussée)

• **Commit `bf91abd` (`M1b1`) :** `rag/config.py`, `rag/chunking.py`, `rag/textnorm.py` (`strip_strike_marks`, `drop_struck_text`), 2 fichiers de tests, `.gitignore`, docs. `bash .claude/check.sh` vert (`166 passed` dans `pytest`).

• **Découpage (68 demi-pages) :** `fixed-400` 312 chunks, `fixed-800` 127, `fixed-1600` 59, `structure` 122. Chaque chunk porte `text` (lu par l'agent, `~~` conservés) et `embed_text` (vectorisé, texte barré retiré). Part barrée maximale dans un chunk : 62 % (`fixed-400`).

• **Sonde indépendante de l'Architecte :** aucun chunk avec un `~~` orphelin, chevauchement minimal de 120 caractères entre voisins (variantes fixes), chaque chunk est un extrait exact du flux, les 55 ancres des 40 questions tiennent chacune entière dans un chunk, dans les 4 variantes.

• **Spec corrigée :** `data/questions.json` utilise `needs` (`[{page, anchor}]`), pas `anchors`.



## 2. Découverte : le modèle d'embeddings ne lit que 128 tokens

• **Vérifié à 3 sources** (`docs/stack.md` §5) : config du modèle, config ONNX téléchargée par fastembed, code fastembed 0.9.1.

• **Effet (ancres lisibles dans les 128 premiers tokens d'au moins un chunk, sur 55) :** `fixed-400` 55, `fixed-800` 41, `fixed-1600` 11, `structure` 32. Tableau complet : spec M1 §2 A.

• **Leçon notée** dans `docs/stack.md` §9 (« à vérifier dans tout projet RAG ») ; option A (ignorer la troncature) ajoutée aux pistes abandonnées.



## 3. Décisions de Mathis (02/12) et points en suspens

• **Décision B :** fenêtres de 128 tokens pour la recherche, score du chunk = meilleure fenêtre, l'agent reçoit le chunk entier ; publier `toutes fenêtres` et `première fenêtre seule`, puis analyser.

• **Option C conditionnelle :** si les gros chunks sont favorisés par leurs multiples fenêtres, vérifier si un modèle plus grand tient dans Actions (`embeddinggemma-300m` 1,24 Go ou `multilingual-e5-large` 2,24 Go).

• **À fixer dans la spec `M1b2` :** taille et chevauchement des fenêtres, critère chiffré de bascule vers C, `chunk_hits_anchor` sur `needs[].anchor` avec `strip_strike_marks`.

• **Limites inchangées :** tableaux p. 147–148 hors regroupement par base et hors `~~`, ordre local p. 199–200. Chemins absolus `/Users/...` dans `docs/` à relativiser avant tout push public.
