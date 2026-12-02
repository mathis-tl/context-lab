# Spécification Vivante : Jalon M1 — Pipeline RAG (Corpus, Questions, Chunking & Éval)

Mis à jour : 2026-12-02 (M1b5 : reprise sans perte, écriture atomique du cache, arrêt propre code 3 et garde-fou par caractères). Consolide l'état actif de M1a (extraction & questions) et les spécifications de M1b (chunking, embeddings, base vectorielle `sqlite-vec`, `recall@k`).



## 1. Partie M1a : Corpus IFAB & Jeu de Questions (`rag/extract_pdf.py`, `rag/corpus.py`, `rag/questions.py`)

**1.** **Source PDF (hors dépôt Git) :** `~/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (*Lois du Jeu IFAB 2026/27*, français, en vigueur au 01/07/2026). Pages imprimées retenues : **117 à 161** (flux 1) et **179 à 201** (flux 2), soit **68 demi-pages**.

**2.** **Extraction (`data/corpus/pages.jsonl`) :** chaque ligne JSONL contient `{"page": int, "lines": [{"text", "level"}]}` (niveau 0 = corps, niveaux 1–3 = titres, `|` pour les tableaux p. 147–148). Extraction actuelle : 1 425 lignes sur 68 demi-pages, `x_tolerance = 2,2 pt` pour les espaces entre mots, complétude $\le 2\text{ \%}$ d'écart (lettres du PDF contre lettres du corpus) sur 68/68 pages ; l'écart mesuré maximal est de 0,09 % (p. 182).

• **Lignes par ligne d'écriture (M1a5) :** les caractères sont regroupés par `base = hauteur_page − matrix[5]` (tolérance 1 pt, `regrouper_par_base`), jamais par `top` (dépend de la police : 19,5 pt d'écart Cambria / Cambria-Bold). Le bas de zone (95 % de la hauteur) se juge sur la base (`ligne_gardee`) : les 4 fins de phrase des p. 131, 132, 139, 179 sont revenues ; les numéros de page restent exclus par `is_decor_digits`. Plus aucune ligne n'a deux polices qui se recouvrent, et plus aucune puce n'est seule : l'ancien code de rattrapage (séparation par police, rattachement des puces, `cluster_lines`, `chars_to_text`…) a été supprimé de `rag/corpus.py` avec ses tests (corpus régénéré identique octet pour octet).

• **Passages barrés `~~texte~~` (M1a5) :** un caractère est barré si un trait de 1,0 pt, rouge sombre `(0.4, 0.0, 0.0, 0.6)`, le recouvre en x et passe à moins de 0,6 × taille au-dessus de sa ligne d'écriture (`indices_barres`) ; `texte_avec_barres` pose `~~` autour de chaque suite, espaces de bord dehors. Les soulignés (trait sur la ligne d'écriture) ne sont pas marqués. Le corpus contient 44 passages `~~` (p. 182 et 185–200) pour 42 traits mesurés : un passage coupé par un caractère non barré en compte deux. Les 55 ancres des 40 questions sont trouvées, avec ou sans `~~`.

• **Limites :** les lignes de tableau (p. 147–148) n'ont ni regroupement par base ni `~~` ; ordre local de lecture p. 199–200, mots en gras isolés p. 199 et en-tête fusionné p. 147 restent non corrigés. Le test de complétude contre le PDF exige `pdfplumber` et le PDF hors dépôt, sinon il est ignoré.

**3.** **Jeu de questions (`data/questions.json`) :** 40 questions avec champs `id`, `type` (`single` / `multi`), `question`, `answer` (déduite des ancres) et `needs` (liste de `{"page": int, "anchor": str}` : 55 passages exacts attendus au total, pour évaluer le retrieval indépendamment des frontières de chunks). Le filtre anti-contamination (retirer les questions auxquelles le LLM répond sans contexte) est exécuté au jalon M3.



## 2. Partie M1b : Chunking, Embeddings, Base Vectorielle & `recall@k`

### A. Paramètres & Constantes (`rag/config.py`)

• `EMBEDDING_MODEL = "google/embeddinggemma-300m"` (source unique `OPTION_C_MODELS["gemma"]`), `EMBEDDING_DIM = 768`, `EMBEDDING_MAX_TOKENS = 2048`, `EMBEDDING_QUERY_PREFIX = "task: search result | query: "`, `EMBEDDING_DOC_PREFIX = "title: none | text: "`.

• `EMBEDDING_CACHE_DIR = ".cache/fastembed"` (à ajouter au `.gitignore`).

• `fastembed` est placé dans le groupe optionnel `embed` de `pyproject.toml` (installé **uniquement dans GitHub Actions**, jamais en local sur MacBook Air M2) et importé dans le constructeur de `FastembedEmbedder`. En local : `FakeEmbedder` déterministe (16 dimensions par défaut, normalisé).

• `sqlite-vec` (0.1.9) est dans les `dependencies` d'exécution. Les vecteurs sont normalisés à longueur 1 avant insertion (`distance L2² = 2 − 2 × cosinus`). Les index `results/index/*.sqlite` sont ignorés par Git (`.gitignore`).

• Variantes comparées : `fixed-400`, `fixed-800`, `fixed-1600` (`FIXED_OVERLAP = 120` caractères) et `structure` (`STRUCTURE_SPLIT_LEVEL = 2`, `STRUCTURE_MAX_CHARS = 1600`, `STRUCTURE_MIN_CHARS = 150`).

• **Vectorisation par chunk entier (M1b4, fin des fenêtres dans le pipeline principal) :** chaque chunk (`embed_text`) est vectorisé en une passe (`embed_documents`), sans découpage en fenêtres glissantes, et inséré dans `sqlite-vec` avec une unique ligne de rang 0 dans `windows`/`vec_windows` (`dim = EMBEDDING_DIM = 768`). Les questions sont vectorisées via `embed_queries`. Le score d'un chunk est la similarité de ce seul vecteur. `FastembedEmbedder.embed` lève `ValueError` au-delà de `EMBEDDING_MAX_TOKENS = 2048` (préfixe et jetons spéciaux inclus). L'empreinte de cache (`make_fingerprint`) inclut modèle, version `fastembed`, `max_tokens`, `overlap` et `prefix` pour isoler les caches entre modèles et préfixes. Tests modèle réel dans `tests/test_real_model.py` (R-G1 à R-G5) sous interrupteur strict `REAL_MODEL_TESTS=1` (ignoré sinon, en échec si `fastembed` ou le modèle manque quand actif).

• **Workflow Actions (`.github/workflows/embed-eval.yml`) :** `workflow_dispatch` seul (jamais sur `push`), `timeout-minutes: 15`, aucun secret (`google/embeddinggemma-300m` récupéré depuis `onnx-community/embeddinggemma-300m-ONNX`, non gated). Dépendances : `uv sync --group dev --group embed`. Étapes : (1) affichage du budget avant calcul (`calls: 0`, `estimated_tokens: 0`, 620 chunks + 40 questions = 660 textes < `MAX_TEXTS = 3000`) ; (2) restauration des caches (`actions/cache@v4` pour le modèle, `actions/cache/restore@v4` pour les vecteurs avec `restore-keys`) ; (3) exécution bloquante de `REAL_MODEL_TESTS=1 uv run pytest tests/test_real_model.py -q` (R-G1 à R-G5) ; (4) calcul des vecteurs manquants (`--deadline-seconds` défaut 780 s, sauvegarde atomique après chaque lot via `on_batch` + `os.replace`, sortie en code 3 sur `DeadlineReached`), construction des index `sqlite-vec` 768 dim, `recall@k` ; (5) sauvegarde du cache vecteurs (`actions/cache/save@v4` avec `if: ${{ always() }}` et clé suffixée `${{ github.run_id }}`) ; (6) résumé du job (statut complet/incomplet code 3, taille du JSON cache) et artefact `results/embed-eval.json` + `results/index/*.sqlite`.

• Évaluation : `KS = (1, 3, 5, 10)`, bootstrap 95 % sur `recall@5` (`BOOTSTRAP_RESAMPLES = 1000`, `BOOTSTRAP_SEED = 0`), séparation `single`/`multi`, diagnostic de troncature (mots dépassant la limite du modèle d'embeddings), affichage budget (`appels API : 0` + nombre de textes par variante).

### B. Règles de découpage (`rag/chunking.py`, `rag/textnorm.py`)

**1.** **Flux (`make_streams`) :** regroupe les pages de numéros consécutifs (117–161 = flux 1 ; 179–201 = flux 2). Aucun chunk ne chevauche deux flux.

**2.** **Double texte et passages barrés `~~…~~` (décision D du 30/11) :** chaque chunk porte deux textes : `text` (affiché à l'agent, marques `~~` conservées) et `embed_text` (`drop_struck_text(text)` : passages `~~…~~` retirés pour l'indexation vectorielle, lève `ValueError` si vide). Les tailles (`size`, `n_chars`, `STRUCTURE_MAX_CHARS`, `STRUCTURE_MIN_CHARS`) sont mesurées sur `text`. `strip_strike_marks` retire uniquement les `~~` (pour `chunk_hits_anchor` en M1b2).

**3.** **Taille fixe (`chunk_fixed`) :** fenêtre de `size` caractères reculant jusqu'à la dernière espace (jamais au milieu d'un mot) ; le chunk suivant commence au début du mot contenant `fin − overlap` (chevauchement $\ge 120$ caractères). **Jamais de coupure à l'intérieur d'un passage `~~…~~`** : si la fin ou le début du chunk suivant tombe dans un passage `~~…~~`, la borne recule au début de ce passage (nombre pair de `~~` garanti dans chaque `text`).

**4.** **Par structure (`chunk_structure`) :** une section commence à une ligne de niveau 1 ou 2 ($\le 2$) ; si > 1 600 caractères, coupée d'abord aux lignes de niveau 3 puis aux frontières de lignes sans chevauchement ; si < 150 caractères, fusionnée avec la suivante du même flux (ou précédente si dernière). Aucun ajout des titres parents dans le texte du chunk.

**5.** **Métadonnées d'un chunk :** `id` (`<variante>-<numéro sur 4 chiffres>`), `variant`, `text`, `embed_text`, `page_start`, `page_end`, `section`, `n_chars`, `n_struck_chars` (caractères barrés hors marques `~~`).

### C. Modules à implémenter pour M1b (tests d'abord)

• **Fait (`M1b1` + `M1b2` + `M1b4`) :** `pyproject.toml` (`sqlite-vec` 0.1.9 + groupe `embed = ["fastembed"]`, `.venv` local 32 Mo), `rag/config.py`, `rag/textnorm.py`, `rag/chunking.py`, `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py` (basculé vers `gemma` 768 dim, chunk entier), `.github/workflows/embed-eval.yml`, `tests/test_chunking.py`, `tests/test_embeddings.py`, `tests/test_store.py`, `tests/test_eval_retrieval.py`, `tests/test_real_model.py` (R-G1 à R-G5).

• **En attente :** lancement manuel du workflow `embed-eval.yml` dans GitHub Actions (après accord explicite de Mathis) pour valider R-G1 à R-G5 sur le modèle réel.

### D. Option C : protocole de test (`M1b3-C`)

• **Résultat et décision (02/12) :** run `gemma` `46934188979` (99 s, 0 appel API) : `recall@5` du modèle seul sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), 0,875 (`fixed-1600`), 0,725 (`structure`) ; `fixed-1600` : intervalle à 95 % [0,750 ; 0,975]. Mots seuls 21, 21, 25, 23 questions ; mélange 0,5 : 25, 26, 32, 26 (inférieur au modèle seul : 26, 27, 35, 29). Run `e5` `46934421970` annulé à 15 minutes, non mesuré. Décision A de Mathis : `gemma` seul devient le modèle de recherche de M1 (branché dans le pipeline par M1b4).

• **Modèles testés (Actions uniquement ; `gemma` retenu par la décision ci-dessus, pas encore branché dans le pipeline) :** `google/embeddinggemma-300m` (`gemma`, 768 dim, 2 048 tokens, 1,24 Go ; préfixes `"task: search result | query: "` et `"title: none | text: "`) et `intfloat/multilingual-e5-large` (`e5`, 1 024 dim, 512 tokens, 2,24 Go ; préfixes `"query: "` et `"passage: "`), déclarés dans `OPTION_C_MODELS` (`rag/config.py`).

• **Préfixes & Cache (`rag/embeddings.py`) :** `FastembedEmbedder` ajoute `embed_queries` / `embed_documents` (préfixe puis `embed()`, qui vérifie `max_tokens` avec préfixe et jetons spéciaux inclus) ; `embed_in_batches` inclut le préfixe dans l'empreinte de cache.

• **Lexical & Mélange (`rag/lexical.py`) :** TF-IDF en Python pur (`[a-zàâçéèêëîïôûùü]+`, longueur > 2, sans liste de mots vides, poids `(1 + ln(n)) * ln(N / df)`, cosinus) et mélange à poids fixe `alpha = 0,5` par z-scores question par question.

• **Évaluation & Garde-fous (`rag/eval_option_c.py`, `.github/workflows/option-c-eval.yml`) :** 1 vecteur par chunk entier (sans fenêtres) sur les 4 variantes (620 chunks + 40 questions = 660 textes), 3 classements (`model`, `lexical`, `mix`), `recall@k`, `passage_recall_at_5` (55 ancres), durées et `tokens_agent`. Garde-fous : `MAX_TEXTS = 3000`, projection de durée par caractères sur un échantillon réparti (8 textes absents du cache par variante, préfixes inclus, `> --max-seconds` -> échec), arrêt propre sur `--deadline-seconds` (défaut 780 s, sauvegarde atomique par lot, code 3 sur `DeadlineReached`), sauvegarde `actions/cache/save@v4` avec `if: ${{ always() }}`, ressources runner (disque ≥ 8 Go, RAM ≥ 7 Go), tests réels bloquants `tests/test_real_option_c.py` (`REAL_MODEL_TESTS=1`, `OPTION_C_MODEL`).

• **Ce qui reste hors bascule M1b4/M1b5 :** mesure de `e5` (à relancer si souhaité après validation Actions de `embed-eval.yml`). Aucun réglage du poids `alpha` (mélange non retenu).
