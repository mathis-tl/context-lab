# Spécification Vivante : Jalon M1 — Pipeline RAG (Corpus, Questions, Chunking & Éval)

Mis à jour : 2026-11-30 (M1a5). Consolide l'état actif de M1a (extraction & questions) et les spécifications de M1b (chunking, embeddings, base vectorielle `sqlite-vec`, `recall@k`).



## 1. Partie M1a : Corpus IFAB & Jeu de Questions (`rag/extract_pdf.py`, `rag/corpus.py`, `rag/questions.py`)

**1.** **Source PDF (hors dépôt Git) :** `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (*Lois du Jeu IFAB 2026/27*, français, en vigueur au 01/07/2026). Pages imprimées retenues : **117 à 161** (flux 1) et **179 à 201** (flux 2), soit **68 demi-pages**.

**2.** **Extraction (`data/corpus/pages.jsonl`) :** chaque ligne JSONL contient `{"page": int, "lines": [{"text", "level"}]}` (niveau 0 = corps, niveaux 1–3 = titres, `|` pour les tableaux p. 147–148). Extraction actuelle : 1 425 lignes sur 68 demi-pages, `x_tolerance = 2,2 pt` pour les espaces entre mots, complétude $\le 2\text{ \%}$ d'écart (lettres du PDF contre lettres du corpus) sur 68/68 pages ; l'écart mesuré maximal est de 0,09 % (p. 182).

• **Lignes par ligne d'écriture (M1a5) :** les caractères sont regroupés par `base = hauteur_page − matrix[5]` (tolérance 1 pt, `regrouper_par_base`), jamais par `top` (dépend de la police : 19,5 pt d'écart Cambria / Cambria-Bold). Le bas de zone (95 % de la hauteur) se juge sur la base (`ligne_gardee`) : les 4 fins de phrase des p. 131, 132, 139, 179 sont revenues ; les numéros de page restent exclus par `is_decor_digits`. Plus aucune ligne n'a deux polices qui se recouvrent, et plus aucune puce n'est seule : l'ancien code de rattrapage (séparation par police, rattachement des puces, `cluster_lines`, `chars_to_text`…) a été supprimé de `rag/corpus.py` avec ses tests (corpus régénéré identique octet pour octet).

• **Passages barrés `~~texte~~` (M1a5) :** un caractère est barré si un trait de 1,0 pt, rouge sombre `(0.4, 0.0, 0.0, 0.6)`, le recouvre en x et passe à moins de 0,6 × taille au-dessus de sa ligne d'écriture (`indices_barres`) ; `texte_avec_barres` pose `~~` autour de chaque suite, espaces de bord dehors. Les soulignés (trait sur la ligne d'écriture) ne sont pas marqués. Le corpus contient 44 passages `~~` (p. 182 et 185–200) pour 42 traits mesurés : un passage coupé par un caractère non barré en compte deux. Les 55 ancres des 40 questions sont trouvées, avec ou sans `~~`.

• **Limites :** les lignes de tableau (p. 147–148) n'ont ni regroupement par base ni `~~` ; ordre local de lecture p. 199–200, mots en gras isolés p. 199 et en-tête fusionné p. 147 restent non corrigés. Le test de complétude contre le PDF exige `pdfplumber` et le PDF hors dépôt, sinon il est ignoré.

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
