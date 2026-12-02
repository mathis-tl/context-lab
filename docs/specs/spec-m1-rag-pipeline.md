# Spécification Vivante : Jalon M1 — Pipeline RAG (Corpus, Questions, Chunking & Éval)

Mis à jour : 2026-12-02 (M1b1 commité, troncature 128 tokens, décision B). Consolide l'état actif de M1a (extraction & questions) et les spécifications de M1b (chunking, embeddings, base vectorielle `sqlite-vec`, `recall@k`).



## 1. Partie M1a : Corpus IFAB & Jeu de Questions (`rag/extract_pdf.py`, `rag/corpus.py`, `rag/questions.py`)

**1.** **Source PDF (hors dépôt Git) :** `~/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (*Lois du Jeu IFAB 2026/27*, français, en vigueur au 01/07/2026). Pages imprimées retenues : **117 à 161** (flux 1) et **179 à 201** (flux 2), soit **68 demi-pages**.

**2.** **Extraction (`data/corpus/pages.jsonl`) :** chaque ligne JSONL contient `{"page": int, "lines": [{"text", "level"}]}` (niveau 0 = corps, niveaux 1–3 = titres, `|` pour les tableaux p. 147–148). Extraction actuelle : 1 425 lignes sur 68 demi-pages, `x_tolerance = 2,2 pt` pour les espaces entre mots, complétude $\le 2\text{ \%}$ d'écart (lettres du PDF contre lettres du corpus) sur 68/68 pages ; l'écart mesuré maximal est de 0,09 % (p. 182).

• **Lignes par ligne d'écriture (M1a5) :** les caractères sont regroupés par `base = hauteur_page − matrix[5]` (tolérance 1 pt, `regrouper_par_base`), jamais par `top` (dépend de la police : 19,5 pt d'écart Cambria / Cambria-Bold). Le bas de zone (95 % de la hauteur) se juge sur la base (`ligne_gardee`) : les 4 fins de phrase des p. 131, 132, 139, 179 sont revenues ; les numéros de page restent exclus par `is_decor_digits`. Plus aucune ligne n'a deux polices qui se recouvrent, et plus aucune puce n'est seule : l'ancien code de rattrapage (séparation par police, rattachement des puces, `cluster_lines`, `chars_to_text`…) a été supprimé de `rag/corpus.py` avec ses tests (corpus régénéré identique octet pour octet).

• **Passages barrés `~~texte~~` (M1a5) :** un caractère est barré si un trait de 1,0 pt, rouge sombre `(0.4, 0.0, 0.0, 0.6)`, le recouvre en x et passe à moins de 0,6 × taille au-dessus de sa ligne d'écriture (`indices_barres`) ; `texte_avec_barres` pose `~~` autour de chaque suite, espaces de bord dehors. Les soulignés (trait sur la ligne d'écriture) ne sont pas marqués. Le corpus contient 44 passages `~~` (p. 182 et 185–200) pour 42 traits mesurés : un passage coupé par un caractère non barré en compte deux. Les 55 ancres des 40 questions sont trouvées, avec ou sans `~~`.

• **Limites :** les lignes de tableau (p. 147–148) n'ont ni regroupement par base ni `~~` ; ordre local de lecture p. 199–200, mots en gras isolés p. 199 et en-tête fusionné p. 147 restent non corrigés. Le test de complétude contre le PDF exige `pdfplumber` et le PDF hors dépôt, sinon il est ignoré.

**3.** **Jeu de questions (`data/questions.json`) :** 40 questions avec champs `id`, `type` (`single` / `multi`), `question`, `answer` (déduite des ancres) et `needs` (liste de `{"page": int, "anchor": str}` : 55 passages exacts attendus au total, pour évaluer le retrieval indépendamment des frontières de chunks). Le filtre anti-contamination (retirer les questions auxquelles le LLM répond sans contexte) est exécuté au jalon M3.



## 2. Partie M1b : Chunking, Embeddings, Base Vectorielle & `recall@k`

### A. Paramètres & Constantes (`rag/config.py`)

• `EMBEDDING_MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"` (modèle symétrique sans préfixe `query:`/`passage:` ; français à confirmer par la mesure `recall@k`).

• `EMBEDDING_CACHE_DIR = ".cache/fastembed"` (à ajouter au `.gitignore`).

• `fastembed` est placé dans le groupe optionnel `embed` de `pyproject.toml` (installé **uniquement dans GitHub Actions**, jamais en local sur MacBook Air M2) et importé dans le constructeur de `FastembedEmbedder`. En local : `FakeEmbedder` déterministe (16 dimensions, normalisé).

• `sqlite-vec` (0.1.9) est dans les `dependencies` d'exécution. Les vecteurs sont normalisés à longueur 1 avant insertion (`distance L2² = 2 − 2 × cosinus`). Les index `results/index/*.sqlite` sont ignorés par Git (`.gitignore`).

• Variantes comparées : `fixed-400`, `fixed-800`, `fixed-1600` (`FIXED_OVERLAP = 120` caractères) et `structure` (`STRUCTURE_SPLIT_LEVEL = 2`, `STRUCTURE_MAX_CHARS = 1600`, `STRUCTURE_MIN_CHARS = 150`).

• **Troncature à 128 tokens (mesurée le 02/12, sources dans `docs/stack.md` §5) :** `EMBEDDING_MAX_TOKENS = 128` (constante à ajouter en M1b2). Le modèle ignore tout ce qui dépasse. Mesure sur `embed_text` avec le vrai découpeur en tokens du modèle (une ancre est « lisible » si elle tient entièrement dans les 128 premiers tokens d'au moins un chunk) :

| Variante | Tokens médians par chunk | Chunks tronqués | Ancres lisibles (sur 55) |
|---|---|---|---|
| `fixed-400` | 105 | 2 / 312 | 55 |
| `fixed-800` | 208 | 126 / 127 | 41 |
| `fixed-1600` | 414 | 58 / 59 | 11 |
| `structure` | 158 | 70 / 122 | 32 |

• **Décision B de Mathis (02/12) — fenêtres de recherche :** chaque chunk est découpé, pour la recherche uniquement, en fenêtres de 128 tokens au plus ; chaque fenêtre a son vecteur ; le score d'un chunk est celui de sa meilleure fenêtre ; l'agent reçoit toujours le chunk entier (`text`). Deux mesures publiées côte à côte : `toutes fenêtres` (décision B) et `première fenêtre seule` (= effet de la troncature, option A). **Biais connu :** un gros chunk a plusieurs fenêtres, donc plusieurs chances d'être bien classé ; à juger en croisant `recall@k` et tokens donnés à l'agent. **Si ce biais se confirme :** vérifier si un modèle qui lit plus loin tient dans Actions (option C : `google/embeddinggemma-300m`, 1,24 Go, 2 048 tokens, préfixes `query`/`text` ; ou `intfloat/multilingual-e5-large`, 2,24 Go, 512 tokens). Les réglages de M1b2 sont fixés dans les trois puces suivantes (décisions de Mathis du 02/12).

• **Fenêtres (`rag/embeddings.py`) :** `WINDOW_TOKENS = 128` (2 jetons spéciaux `<s>` et `</s>`, soit **126 tokens utiles**), `WINDOW_OVERLAP = 32` tokens, **pas de 94**. `ModelTokenizer` charge `tokenizer.json` (copie sans troncature ni remplissage) et `make_windows` découpe `embed_text` par plages de caractères (`offsets`) sans décodage token vers texte. Comme retokeniser une fenêtre isolée peut ajouter 1 token, `make_windows` accepte `count` et raccourcit `fin` d'un token à la fois tant que `count(fenêtre) > 128`, en levant `ValueError` si un trou (`fin ≤ debut + pas`) ou une fenêtre vide surviendrait. `FastembedEmbedder.embed` lève `ValueError` au-delà de 128 tokens (jetons spéciaux inclus). `run_evaluation` publie `"window_unit": "tokens"` (avec `fastembed`) ou `"mots"` (avec `FakeEmbedder`). Tests modèle réel dans `tests/test_real_model.py` sous interrupteur strict `REAL_MODEL_TESTS=1` (ignoré sinon, en échec `ImportError` si `fastembed`/`tokenizers` manquent quand actif) : toutes les fenêtres des 4 variantes ≤ 128 tokens, couverture complète, 55 ancres préservées, et `test_truncation_point_matches_model`.

• **Critère de bascule vers l'option C (décision « B » du 02/12) :** bascule si (a) le `recall@5` `toutes fenêtres` de `fixed-1600` dépasse celui de `fixed-400` d'au moins 10 points (4 questions sur 40) ET la borne basse de l'intervalle bootstrap 95 % de la différence appariée est > 0, OU (b) le meilleur `recall@5` toutes variantes confondues est < 0,80 (moins de 32 questions sur 40 retrouvées). Toujours croiser avec les tokens donnés à l'agent (k × tokens médians du chunk : `fixed-1600` à k = 5 ≈ 2 070 tokens, `fixed-400` ≈ 525). Seuils non calibrés (aucun `recall@k` mesuré à ce jour) : à relire après le premier résultat. Limite : avec 40 questions, une question vaut 2,5 points et les intervalles sont larges.

• **Workflow Actions (`.github/workflows/embed-eval.yml`) :** `workflow_dispatch` seul (jamais sur `push`), `timeout-minutes: 15`, aucun secret (le modèle tourne dans le runner, 0 appel API). Dépendances : `uv sync --group dev --group embed`. Étapes : (1) affichage du budget avant calcul (`calls: 0`, `estimated_tokens: 0`, nombre de textes par variante) et refus au-delà de `MAX_TEXTS = 3000` (≈ 2,5 × l'estimation ; remplace `--max-calls`, sans objet sans API) ; (2) restauration des caches `actions/cache` : modèle (`.cache/fastembed`) et vecteurs, indexés par l'empreinte de `(modèle, version de `fastembed`, `WINDOW_TOKENS`, `WINDOW_OVERLAP`, texte de la fenêtre)` ; une relance sans changement ne recalcule rien (contrainte 4) ; (3) exécution bloquante de `REAL_MODEL_TESTS=1 uv run pytest tests/test_real_model.py -q` ; (4) calcul des vecteurs manquants, construction des index `sqlite-vec`, `recall@k` ; (5) résumé du job (modèle, `window_unit`, budget annoncé, textes calculés / lus dans le cache, durée par étape, tableau `recall@k` en `toutes fenêtres` et `première fenêtre seule`, verdict du critère ci-dessus) ; (6) artefact : index `sqlite` et JSON des résultats. À reconfirmer dans la doc GitHub : éviction des caches non utilisés depuis 7 jours (coût d'une éviction : environ 1 200 vecteurs à recalculer, 0 appel API). Durée réelle : non mesurée, donnée par le premier lancement.

• Évaluation : `KS = (1, 3, 5, 10)`, bootstrap 95 % sur `recall@5` (`BOOTSTRAP_RESAMPLES = 1000`, `BOOTSTRAP_SEED = 0`), séparation `single`/`multi`, diagnostic de troncature (mots dépassant la limite du modèle d'embeddings), affichage budget (`appels API : 0` + nombre de textes par variante).

### B. Règles de découpage (`rag/chunking.py`, `rag/textnorm.py`)

**1.** **Flux (`make_streams`) :** regroupe les pages de numéros consécutifs (117–161 = flux 1 ; 179–201 = flux 2). Aucun chunk ne chevauche deux flux.

**2.** **Double texte et passages barrés `~~…~~` (décision D du 30/11) :** chaque chunk porte deux textes : `text` (affiché à l'agent, marques `~~` conservées) et `embed_text` (`drop_struck_text(text)` : passages `~~…~~` retirés pour l'indexation vectorielle, lève `ValueError` si vide). Les tailles (`size`, `n_chars`, `STRUCTURE_MAX_CHARS`, `STRUCTURE_MIN_CHARS`) sont mesurées sur `text`. `strip_strike_marks` retire uniquement les `~~` (pour `chunk_hits_anchor` en M1b2).

**3.** **Taille fixe (`chunk_fixed`) :** fenêtre de `size` caractères reculant jusqu'à la dernière espace (jamais au milieu d'un mot) ; le chunk suivant commence au début du mot contenant `fin − overlap` (chevauchement $\ge 120$ caractères). **Jamais de coupure à l'intérieur d'un passage `~~…~~`** : si la fin ou le début du chunk suivant tombe dans un passage `~~…~~`, la borne recule au début de ce passage (nombre pair de `~~` garanti dans chaque `text`).

**4.** **Par structure (`chunk_structure`) :** une section commence à une ligne de niveau 1 ou 2 ($\le 2$) ; si > 1 600 caractères, coupée d'abord aux lignes de niveau 3 puis aux frontières de lignes sans chevauchement ; si < 150 caractères, fusionnée avec la suivante du même flux (ou précédente si dernière). Aucun ajout des titres parents dans le texte du chunk.

**5.** **Métadonnées d'un chunk :** `id` (`<variante>-<numéro sur 4 chiffres>`), `variant`, `text`, `embed_text`, `page_start`, `page_end`, `section`, `n_chars`, `n_struck_chars` (caractères barrés hors marques `~~`).

### C. Modules à implémenter pour M1b (tests d'abord)

• **Fait (`M1b1` + `M1b2`) :** `pyproject.toml` (`sqlite-vec` 0.1.9 + groupe `embed = ["fastembed"]`, `.venv` local 32 Mo), `rag/config.py`, `rag/textnorm.py`, `rag/chunking.py`, `rag/embeddings.py`, `rag/store.py`, `rag/eval_retrieval.py`, `.github/workflows/embed-eval.yml`, `tests/test_chunking.py`, `tests/test_embeddings.py`, `tests/test_store.py`, `tests/test_eval_retrieval.py`.

• **En attente :** premier lancement manuel du workflow `embed-eval.yml` dans GitHub Actions (après commit/push sur accord de Mathis) pour obtenir les mesures `recall@k` réelles.

### D. Option C : protocole de test (`M1b3-C`)

• **Résultat et décision (02/12) :** run `gemma` `46934188979` (99 s, 0 appel API) : `recall@5` du modèle seul sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), 0,875 (`fixed-1600`), 0,725 (`structure`) ; `fixed-1600` : intervalle à 95 % [0,750 ; 0,975]. Mots seuls 21, 21, 25, 23 questions ; mélange 0,5 : 25, 26, 32, 26 (inférieur au modèle seul : 26, 27, 35, 29). Run `e5` `46934421970` annulé à 15 minutes, non mesuré. Décision A de Mathis : `gemma` seul, sans mots, devient le modèle de recherche de M1 ; le branchement dans le pipeline reste à faire.

• **Modèles testés (Actions uniquement ; `gemma` retenu par la décision ci-dessus, pas encore branché dans le pipeline) :** `google/embeddinggemma-300m` (`gemma`, 768 dim, 2 048 tokens, 1,24 Go ; préfixes `"task: search result | query: "` et `"title: none | text: "`) et `intfloat/multilingual-e5-large` (`e5`, 1 024 dim, 512 tokens, 2,24 Go ; préfixes `"query: "` et `"passage: "`), déclarés dans `OPTION_C_MODELS` (`rag/config.py`).

• **Préfixes & Cache (`rag/embeddings.py`) :** `FastembedEmbedder` ajoute `embed_queries` / `embed_documents` (préfixe puis `embed()`, qui vérifie `max_tokens` avec préfixe et jetons spéciaux inclus) ; `embed_in_batches` inclut le préfixe dans l'empreinte de cache.

• **Lexical & Mélange (`rag/lexical.py`) :** TF-IDF en Python pur (`[a-zàâçéèêëîïôûùü]+`, longueur > 2, sans liste de mots vides, poids `(1 + ln(n)) * ln(N / df)`, cosinus) et mélange à poids fixe `alpha = 0,5` par z-scores question par question.

• **Évaluation & Garde-fous (`rag/eval_option_c.py`, `.github/workflows/option-c-eval.yml`) :** 1 vecteur par chunk entier (sans fenêtres) sur les 4 variantes (620 chunks + 40 questions = 660 textes), 3 classements (`model`, `lexical`, `mix`), `recall@k`, `passage_recall_at_5` (55 ancres), durées et `tokens_agent`. Garde-fous : `MAX_TEXTS = 3000`, projection de durée après `--probe-batch` textes (`> --max-seconds` -> échec), ressources runner (disque ≥ 8 Go, RAM ≥ 7 Go), tests réels bloquants `tests/test_real_option_c.py` (`REAL_MODEL_TESTS=1`, `OPTION_C_MODEL`).

• **Ce qui n'est PAS fait :** bascule de `EMBEDDING_MODEL` vers `gemma`, index `sqlite-vec` pour `gemma`, mesure de `e5`. **Défaut connu du workflow :** les vecteurs en cache ne sont enregistrés qu'à la fin d'un run réussi, et le garde-fou de durée ne mesure que les 32 premiers textes (petits chunks de `fixed-400`). Aucun réglage du poids `alpha` (mélange non retenu).
