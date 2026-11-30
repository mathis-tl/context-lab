# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-11-30 (fin de la passe `M1a3` + refonte de l'architecture documentaire).



## 1. Ce qui a été livré et vérifié dans `rag/` et `tests/`

• **`bash .claude/check.sh` vert :** `ruff check .` OK, `160 passed` dans `pytest`, `code_map.py --check` OK.

• **Mots collés corrigés :** `x_tolerance = 2.2` dans `rag/extract_pdf.py` (corrige notamment p. 200 « rouge direct »).

• **Tableaux extraits :** pages 147 et 148 lues en tableaux Markdown (`|`) à 3 colonnes (11 lignes de tableau au total).

• **Puces rattachées :** les puces isolées sur une ligne à part sont passées de 95 à 11 sur l'ensemble des 68 demi-pages.

• **Jeu de questions :** 40 questions validées dans `data/questions.json` avec ancres exactes et champ `answer` ; filtre anti-contamination prévu au jalon M3.



## 2. Découverte ouverte sur le PDF (en attente de décision)

• **Pourquoi les traits barrés et quelques puces/bas de page résistaient :** la coordonnée `top` renvoyée par `pdfplumber` dépend de la boîte invisible de chaque police (`+13,2 pt` au-dessus de la ligne d'écriture en Cambria contre `−6,3 pt` en Cambria-Bold, soit `19,5 pt` d'écart).

• **Piste identifiée (non lancée) :** utiliser la vraie ligne d'écriture (`base = page.height - char["matrix"][5]`) au lieu de `top` permettrait de rattacher les ~5 passages barrés (`~~texte~~`), les 11 puces isolées restantes et 4 fins de lignes coupées en bas de page (p. 131, 132, 139, 199).

• **Limites déjà acceptées comme non corrigées :** ordre local de lecture p. 199–200, mots en gras isolés p. 199, en-tête fusionné p. 147.



## 3. Fichiers modifiés non encore commités sur `m1-rag`

• Code & données : `rag/` (`extract_pdf.py`, `corpus.py`, `questions.py`, `textnorm.py`), `tests/`, `data/`, `pyproject.toml`, `uv.lock`.

• Nouvelle architecture documentaire : `CLAUDE.md`, `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`, `docs/PISTES_ABANDONNEES.md`, `docs/specs/spec-m1-rag-pipeline.md`, `docs/archive/`, `scripts/sync_obsidian.py`, `.claude/check.sh`, `.gitignore`.
