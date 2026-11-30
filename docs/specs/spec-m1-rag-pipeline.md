# Spécification Vivante : Jalon M1 — Pipeline RAG (Corpus, Questions, Chunking & Éval)

Mis à jour : 2026-11-30. Consolide l'état actif de M1a (extraction & questions) et les spécifications de M1b (chunking, embeddings, base vectorielle `sqlite-vec`, `recall@k`).



## 1. Partie M1a : Corpus IFAB & Jeu de Questions (`rag/extract_pdf.py`, `rag/corpus.py`, `rag/questions.py`)

**1.** **Source PDF (hors dépôt Git) :** `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (*Lois du Jeu IFAB 2026/27*, français, en vigueur au 01/07/2026). Pages imprimées retenues : **117 à 161** (flux 1) et **179 à 201** (flux 2), soit **68 demi-pages**.

**2.** **Extraction (`data/corpus/pages.jsonl`) :** chaque ligne JSONL contient `{"page": int, "level": int (0..3), "text": str}`. Extraction actuelle : 1 432 lignes (niveau 0 = corps, niveaux 1–3 = titres, `|` pour les tableaux p. 147–148), `x_tolerance = 2.2`, complétude $\le 2\text{ \%}$ d'écart sur 68/68 pages.

**3.** **Jeu de questions (`data/questions.json`) :** 40 questions avec champs `id`, `type` (`single` / `multi`), `question`, `answer` (déduite des ancres) et `anchors` (passages exacts attendus pour évaluer le retrieval indépendamment des frontières de chunks). Le filtre anti-contamination (retirer les questions auxquelles le LLM répond sans contexte) est exécuté au jalon M3.



## 2. Partie M1b : Chunking, Embeddings, Base Vectorielle & `recall@k`

### A. Paramètres & Constantes (`rag/config.py`)

• `EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"` (modèle symétrique sans préfixe `query:`/`passage:` ; français à confirmer par la mesure `recall@k`).

• `EMBEDDING_CACHE_DIR = ".cache/fastembed"` (à ajouter au `.gitignore`).

• `fastembed` est placé dans le groupe optionnel `embed` de `pyproject.toml` (installé **uniquement dans GitHub Actions**, jamais en local sur MacBook Air M2) et importé dans le constructeur de `FastembedEmbedder`. En local : `FakeEmbedder` déterministe (16 dimensions, normalisé).

• `sqlite-vec` (0.1.9) est dans les `dependencies` d'exécution. Les vecteurs sont normalisés à longueur 1 avant insertion (`distance L2² = 2 − 2 × cosinus`). Les index `results/index/*.sqlite` sont ignorés par Git (`.gitignore`).

• Variantes comparées : `fixed-400`, `fixed-800`, `fixed-1600` (`FIXED_OVERLAP = 120` caractères) et `structure` (`STRUCTURE_SPLIT_LEVEL = 2`, `STRUCTURE_MAX_CHARS = 1600`, `STRUCTURE_MIN_CHARS = 150`).

• Évaluation : `KS = (1, 3, 5, 10)`, bootstrap 95 % sur `recall@5` (`BOOTSTRAP_RESAMPLES = 1000`, `BOOTSTRAP_SEED = 0`), séparation `single`/`multi`, diagnostic de troncature (mots dépassant la limite du modèle d'embeddings), affichage budget (`appels API : 0` + nombre de textes par variante).

### B. Règles de découpage (`rag/chunking.py`)

**1.** **Flux (`make_streams`) :** regroupe les pages de numéros consécutifs (117–161 = flux 1 ; 179–201 = flux 2). Aucun chunk ne chevauche deux flux.

**2.** **Taille fixe (`chunk_fixed`) :** fenêtre de `size` caractères reculant jusqu'à la dernière espace (jamais au milieu d'un mot) ; le chunk suivant commence au début du mot contenant `fin − overlap` (chevauchement $\ge 120$ caractères).

**3.** **Par structure (`chunk_structure`) :** une section commence à une ligne de niveau $\le 2$ ; si > 1 600 caractères, coupée d'abord aux lignes de niveau 3 puis aux frontières de lignes sans chevauchement ; si < 150 caractères, fusionnée avec la suivante du même flux (ou précédente si dernière). Aucun ajout des titres parents dans le texte du chunk.

**4.** **Métadonnées d'un chunk :** `id` (`<variante>-<numéro sur 4 chiffres>`), `variant`, `text`, `page_start`, `page_end`, `section`, `n_chars`.

### C. Modules à implémenter pour M1b (tests d'abord)

• `rag/config.py` (constantes).

• `rag/chunking.py` + `tests/test_chunking.py`.

• `rag/embeddings.py` (`normalize`, `FakeEmbedder`, `FastembedEmbedder`, `embed_in_batches`) + `rag/store.py` (`build_index`, `search` sur `sqlite-vec`).

• `rag/eval_retrieval.py` (`chunk_hits_anchor`, `recall_at_k`, bootstrap, diagnostic de troncature) + `tests/test_eval_retrieval.py`.
