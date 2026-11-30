# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-11-30 (fin du ticket `M1a5`).



## 1. Ce qui a été livré et vérifié

• **`bash .claude/check.sh` :** `ruff`, `177 passed` dans `pytest` (12 tests de `rag/corpus.py` et 5 tests de données ajoutés).

• **Lignes par ligne d'écriture :** `_lignes_de_moitie` (`rag/extract_pdf.py`) regroupe les caractères par `base = hauteur − matrix[5]` (tolérance 1 pt) et juge le bas de page sur la base. Corpus : 1 425 lignes (contre 1 432), 0 puce seule, 4 fins de phrase retrouvées (p. 131, 132, 139, 179).

• **Barrés :** 44 passages `~~…~~` (42 traits mesurés ; 2 de plus car un passage peut être coupé par un caractère non barré). 55 ancres sur 55 trouvées, avec ou sans `~~`.

• **Complétude :** écart maximal 0,09 % par page (lettres du PDF contre lettres du corpus), contre 2 % toléré.

• **Code devenu inutile :** `_separer_polices` supprimée de `extract_pdf.py` (0 ligne modifiée après le changement) ; `fusionner_puces` n'est plus appelée (0 puce seule). Leurs fonctions et tests dans `rag/corpus.py` restent, inutilisés.



## 2. Points en suspens

• Limites non corrigées : lignes de tableau p. 147–148 (pas de `~~`), ordre local p. 199–200, mots en gras isolés p. 199, en-tête fusionné p. 147.

• Le test de complétude contre le PDF est ignoré si `pdfplumber` ou le PDF (hors dépôt) manque.

• Décision de Mathis : lancer M1b ; supprimer ou garder le code inutilisé de `rag/corpus.py`.



## 3. Fichiers modifiés non commités sur `m1-rag`

`rag/extract_pdf.py`, `rag/corpus.py`, `tests/test_corpus.py`, `tests/test_data_valides.py`, `data/corpus/pages.jsonl`, `docs/specs/spec-m1-rag-pipeline.md`, `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`.
