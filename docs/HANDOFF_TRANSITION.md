# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-11-30 (fin de M1a : tickets `M1a5` + nettoyage ; prochaine session dédiée à M1b).



## 1. Ce qui a été livré et vérifié (branche `m1-rag`, non poussée)

• **Commits :** `08bd7f0` (architecture documentaire en 5 zones), `e1d721d` (extraction M1a et 40 questions), `280939e` (lignes par ligne d'écriture et barrés `~~`), `b7645c2` (suppression du code de rattrapage devenu inutile).

• **`bash .claude/check.sh` vert :** `ruff`, `149 passed` dans `pytest` (28 tests du code supprimé retirés), `code_map.py --check`.

• **Corpus (`data/corpus/pages.jsonl`) :** 1 425 lignes sur 68 demi-pages, regroupées par ligne d'écriture (`base = hauteur − matrix[5]`, tolérance 1 pt). 44 passages barrés marqués `~~…~~` (42 traits rouge sombre de 1,0 pt, p. 182–200 ; un trait coupé par un caractère non barré donne deux passages). 4 fins de phrase récupérées (p. 131, 132, 139, 179), puces rattachées au bon élément, mots en gras de la p. 199 replacés dans leur phrase. Écart de complétude maximal : 0,09 % des lettres (p. 182).

• **Questions :** les 55 ancres des 40 questions sont trouvées mot pour mot ; aucune ne touche un passage barré.



## 2. Points ouverts pour M1b

• **Décision à prendre en premier :** que faire du texte barré (anciennes règles) dans les chunks et les embeddings ? Le garder tel quel, retirer seulement les `~~`, ou le retirer du texte vectorisé. Une sonde courte peut mesurer combien de caractères barrés tombent dans chaque variante de chunk.

• **Contrat d'évaluation :** `chunk_hits_anchor` doit ignorer les marques `~~` pour comparer les ancres au texte des chunks.

• **Limites encore acceptées :** les lignes de tableau p. 147–148 ne passent ni par le regroupement par base ni par les `~~` ; l'en-tête p. 147 est fusionné ; l'ordre de lecture local p. 199–200 n'est pas corrigé. Le test de complétude contre le PDF est ignoré si `pdfplumber` ou le PDF (hors dépôt) manque.

• **Avant tout push du dépôt public :** `docs/STATE.md` et `docs/specs/spec-m1-rag-pipeline.md` contiennent des chemins absolus `/Users/...`, à remplacer par des liens relatifs.
