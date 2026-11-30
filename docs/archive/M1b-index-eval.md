# Spec M1b : chunking, embeddings, base vectorielle, recall@k, workflow

**Jalon :** M1, partie 2 sur 2. **Prérequis :** M1a validée par Mathis. Vérifier que `data/corpus/pages.jsonl` et `data/questions.json` existent, que `uv run pytest -q tests/test_data_valides.py` passe, et que `data/corpus/SOURCE.md` existe. Sinon : « Bloqué » dans le rapport, arrêt.
**Exécutant :** petit modèle. T0 à T6 en local, sans aucun appel API ni téléchargement de modèle d'embeddings (voir « Décisions »). T7 est une seconde session, après le run dans GitHub Actions.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter (la session d'architecture s'en charge).
**Appels API consommés :** 0 (les embeddings tournent en local sur le runner GitHub Actions, avec `fastembed` ; aucun fournisseur d'API n'est appelé).

## But

Comparer deux stratégies de découpage (taille fixe avec chevauchement ; découpage par structure) sur la qualité du retrieval, et livrer le tableau comparatif. Le recall@k d'une question vaut la part de ses ancres (passages nécessaires, définis en M1a) qui apparaissent dans les k premiers chunks remontés. Une ancre est « trouvée » si le texte d'un des k chunks la contient, ce qui permet de comparer des découpages différents sans dépendre des frontières des chunks.

## Décisions déjà prises (ne pas les rouvrir)

- **Embeddings :** `fastembed` avec `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (choix de `docs/stack.md`). Le nom du modèle vit dans une seule constante `EMBEDDING_MODEL` de `rag/config.py` (changer de modèle = une ligne). Pas de préfixe « query: » ou « passage: » (modèle symétrique). **Le français de ce modèle n'est pas confirmé** : M1b le mesure par le recall@k, il ne le suppose pas.
- **`fastembed` n'est jamais installé en local** (147 Mo d'environnement et 240 Mo de modèle, mesurés en M0, contre un Mac à peu d'espace disque). Il est dans un groupe de dépendances `embed` installé seulement dans GitHub Actions. En local : un faux modèle déterministe (`FakeEmbedder`) pour les tests et pour un essai de bout en bout. Le code importe `fastembed` dans la fonction qui l'utilise, jamais en tête de module.
- **`sqlite-vec` 0.1.9** (choix de `docs/stack.md`) dans les `dependencies` d'exécution : 0,256 Mo mesuré, nécessaire aux tests locaux de la base. **Hypothèse à vérifier en T0** : le `sqlite3` du Python installé par `uv` doit autoriser le chargement d'extensions. Sinon « Bloqué ».
- **Vecteurs normalisés** à longueur 1 avant insertion, et distance L2 par défaut de `sqlite-vec`. Pour des vecteurs de longueur 1, `distance² = 2 − 2 × cosinus` : le classement est identique à celui de la similarité cosinus.
- **Quatre variantes d'index**, nommées ainsi partout : `fixed-400`, `fixed-800`, `fixed-1600` (taille fixe en caractères, chevauchement de 120 caractères) et `structure`. Raison des trois tailles : comparer « taille fixe » à « structure » avec une seule taille arbitraire ne prouverait rien ; trois tailles montrent si l'effet vient de la stratégie ou de la taille.
- **Découpage à taille fixe :** fenêtre de `size` caractères sur le texte continu d'un « flux » ; la fin recule jusqu'à la dernière espace (jamais au milieu d'un mot) ; le début du chunk suivant est le début du mot qui contient la position `fin − chevauchement` (donc chevauchement ≥ 120 caractères). Un **flux** est un groupe de pages imprimées consécutives (117 à 161 est un flux, 179 à 201 un autre) : aucun chunk ne chevauche deux flux. Les lignes d'un flux sont jointes par `\n`.
- **Découpage par structure :** un chunk par section, une section commençant à une ligne de niveau ≤ `STRUCTURE_SPLIT_LEVEL` (valeur 2) et finissant avant la suivante ; la ligne de titre est le début du chunk ; texte avant le premier titre d'un flux : sa propre section. Section de plus de `STRUCTURE_MAX_CHARS` (1600) caractères : coupée d'abord aux lignes de niveau 3, puis, si encore trop longue, aux frontières de lignes en accumulant jusqu'à la limite (sans chevauchement ; une ligne seule plus longue que la limite reste un chunk). Section de moins de `STRUCTURE_MIN_CHARS` (150) caractères : fusionnée avec la suivante du même flux (avec la précédente si c'est la dernière). Les parents du titre ne sont **pas** ajoutés au texte du chunk (sinon on mélangerait « structure » et « contexte ajouté »). Si M1a a trouvé moins de 2 niveaux de titres, utiliser tous les niveaux trouvés et le noter dans le rapport.
- **Métadonnées d'un chunk :** `id` (`<variante>-<numéro sur 4 chiffres>`), `variant`, `text`, `page_start`, `page_end`, `section` (texte du dernier titre de niveau ≤ 2 rencontré avant ou dans le chunk, ou chaîne vide), `n_chars`.
- **k évalués :** 1, 3, 5, 10. Rappel par question puis moyenne sur les questions (chaque question pèse autant). Résultats aussi séparés par type (`single`, `multi`).
- **Incertitude :** intervalle de confiance à 95 % de la moyenne du recall@5, par rééchantillonnage (bootstrap : 1 000 tirages avec remise des questions, graine 0, bornes aux 2,5 % et 97,5 %). Avec 40 questions, un écart de quelques points entre deux variantes peut n'être que du bruit : le tableau doit le montrer. C'est une estimation, à marquer comme telle.
- **Troncature :** un modèle d'embeddings ignore la fin d'un texte trop long. Diagnostic : mesurer à partir de combien de mots ajouter du texte ne change plus le vecteur (voir T5), puis la part des chunks de chaque variante qui dépasse ce nombre de mots. Les mots sont un indicateur approximatif des tokens du modèle, à écrire comme tel.
- **Coût d'un lancement (règle de budget de `CLAUDE.md`) :** avant de calculer des embeddings, afficher « appels API : 0 (embeddings locaux) » et, par variante, le nombre de textes à encoder.
- **Index non versionnés :** `results/index/*.sqlite` est ignoré par git (à ajouter au `.gitignore`) ; il se reconstruit en quelques minutes sur le runner et se publie en artefact. Aucun cache d'embeddings à ajouter (aucun appel API à économiser) ; le temps réel de calcul est mesuré.
- **Convention de docstring** de `CLAUDE.md` pour toute fonction non triviale, en français.

## Tâches

### T0 : Dépendances et sonde `sqlite-vec`

- `pyproject.toml` : ajouter `sqlite-vec` aux `dependencies` ; groupe `embed = ["fastembed"]` ; ne pas installer ce groupe en local. `uv lock` (le fichier `uv.lock` est versionné).
- `uv sync`, puis `du -sh .venv` (avant : valeur de M1a ; après) et paquets ajoutés (nom, version).
- Sonde : un script jetable dans `$CLAUDE_JOB_DIR/tmp/` qui ouvre `sqlite3.connect(":memory:")`, charge l'extension (`enable_load_extension(True)` puis `sqlite_vec.load(db)`), crée une table `vec0` de 4 dimensions, insère 2 vecteurs, fait une recherche des 1 plus proche, imprime 3 lignes. Si `enable_load_extension` n'existe pas ou échoue : « Bloqué : T3 et T6 », faire seulement T1, T2, T4 puis arrêt.
- Critère : sonde réussie ; `.claude/check.sh` passe.

### T1 : `rag/config.py`

Constantes uniquement, avec un commentaire d'une ligne chacune : `EMBEDDING_MODEL`, `EMBEDDING_CACHE_DIR` (`.cache/fastembed`, à ajouter au `.gitignore`), `FIXED_SIZES = (400, 800, 1600)`, `FIXED_OVERLAP = 120`, `STRUCTURE_SPLIT_LEVEL = 2`, `STRUCTURE_MAX_CHARS = 1600`, `STRUCTURE_MIN_CHARS = 150`, `KS = (1, 3, 5, 10)`, `INDEX_DIR = "results/index"`, `BOOTSTRAP_RESAMPLES = 1000`, `BOOTSTRAP_SEED = 0`. Pas de test.

### T2 : `rag/chunking.py` (tests d'abord : rouge, puis vert)

Entrée commune : une liste de « lignes » `{"page": int, "level": int, "text": str}` dans l'ordre de lecture, regroupées en flux par `make_streams(pages)` (pages venant de `load_pages`). Sortie : liste de chunks avec les métadonnées de « Décisions ».

| Fonction | Rôle | Tests (`tests/test_chunking.py`) |
| --- | --- | --- |
| `make_streams(pages)` | Groupe les pages en flux de numéros consécutifs et aplatit leurs lignes | Pages 1, 2, 3, 7, 8 → 2 flux ; ordre des lignes conservé ; liste vide → liste vide |
| `chunk_fixed(stream, size, overlap)` | Découpage à taille fixe avec chevauchement, sans couper de mot | Texte plus court que `size` → 1 chunk ; aucun chunk de plus de `size` caractères (hors mot isolé plus long) ; chaque chunk commence et finit à une frontière de mot ; deux chunks consécutifs partagent au moins `overlap` caractères ; l'union des chunks couvre tout le texte ; texte vide → liste vide ; **propriété** : pour 200 positions tirées au hasard (graine fixe) dans un texte synthétique de 5 000 caractères, la sous-chaîne de 60 caractères qui commence là est contenue en entier dans au moins un chunk, pour `size` 400, 800 et 1600 ; `page_start` et `page_end` corrects sur un flux de 3 pages |
| `chunk_structure(stream, split_level, max_chars, min_chars)` | Découpage par sections de titres | Lignes de niveaux `[1,0,0,2,0,1,0]` → un chunk par titre de niveau ≤ 2 ; la ligne de titre ouvre son chunk ; section trop longue coupée aux lignes de niveau 3 puis aux frontières de lignes, chaque morceau ≤ `max_chars` sauf une ligne seule trop longue ; section courte fusionnée avec la suivante ; chaque ligne d'entrée est dans exactement un chunk (aucun chevauchement, aucune perte) ; texte avant le premier titre : section propre ; aucun chunk vide |
| `build_variants(pages)` | Produit les chunks des 4 variantes | Clés `fixed-400`, `fixed-800`, `fixed-1600`, `structure` ; aucun chunk ne couvre deux flux ; identifiants uniques par variante |

- Ordre : tests (rouge, sortie collée dans le rapport), puis le code (vert).
- Critère : `.claude/check.sh` passe.

### T3 : `rag/embeddings.py` et `rag/store.py` (tests d'abord)

| Fonction | Rôle | Tests |
| --- | --- | --- |
| `normalize(vecteur)` | Ramène un vecteur à la longueur 1 | `[3, 4]` → `[0.6, 0.8]` ; vecteur nul → vecteur nul (pas de division par zéro) |
| `FakeEmbedder` (classe) | Faux modèle déterministe pour les tests : vecteur de 16 dimensions tiré d'un hachage du texte, de longueur 1 | Même texte → même vecteur ; textes différents → vecteurs différents ; longueur 1 |
| `FastembedEmbedder` (classe) | Adaptateur de `fastembed` : `embed(textes) -> list[list[float]]` ; import de `fastembed` dans le constructeur ; vérifie que `EMBEDDING_MODEL` figure dans la liste des modèles gérés (`TextEmbedding.list_supported_models()`), sinon erreur avec les noms proches | Non testé en local ; un test `pytest.importorskip("fastembed")` seulement |
| `embed_in_batches(embedder, textes, batch_size)` | Encode par paquets en conservant l'ordre, normalise | 5 textes, paquets de 2 → 5 vecteurs dans l'ordre ; liste vide → liste vide |
| `build_index(chemin, chunks, vecteurs)` (`store.py`) | Écrit un fichier SQLite : table `chunks` (métadonnées) et table `vec0` des vecteurs, mêmes `rowid` | Fichier créé ; nombre de lignes égal dans les deux tables ; un fichier existant est remplacé ; longueurs de listes différentes → erreur |
| `search(chemin, vecteur, k)` (`store.py`) | Renvoie les k chunks les plus proches, du plus proche au plus éloigné, avec leur distance | Interroger avec le vecteur d'un chunk le renvoie en premier (distance ≈ 0) ; `k` plus grand que le nombre de chunks → tous ; métadonnées relues identiques |

- Ordre : tests (rouge), puis le code (vert).
- Critère : `.claude/check.sh` passe.

### T4 : `rag/eval_retrieval.py` : fonctions pures (tests d'abord)

| Fonction | Rôle | Tests (`tests/test_eval_retrieval.py`) |
| --- | --- | --- |
| `chunk_hits_anchor(texte_chunk, ancre)` | Dit si le chunk contient l'ancre (après `normalize_for_match` des deux) | Différences d'espaces, de casse, d'apostrophes ignorées ; ancre absente → faux |
| `recall_for_question(chunks_classes, ancres, k)` | Part des ancres trouvées dans les k premiers chunks | 2 ancres, 1 trouvée → 0,5 ; `k` plus grand que la liste → tout est regardé ; aucune ancre fournie → erreur |
| `anchor_coverage(chunks, questions)` | Liste les ancres qu'aucun chunk d'une variante ne contient (couples identifiant de question, ancre) | Couverture complète → liste vide ; ancre coupée en deux par les frontières → listée |
| `bootstrap_ci(valeurs, n, graine)` | Intervalle de confiance à 95 % de la moyenne par bootstrap | Valeurs toutes égales à 0,5 → (0,5 ; 0,5) ; même graine → même résultat ; deux valeurs 0 et 1 → intervalle dans [0 ; 1] et contenant 0,5 ; liste vide → erreur |
| `effective_word_limit(embedder, texte, paliers)` | Plus petit palier de mots N tel que le vecteur du texte tronqué à N mots est le même (cosinus ≥ 0,9999) que celui du palier suivant : au-delà de N mots, ajouter du texte ne change plus rien | Faux modèle qui ignore tout après 50 mots, paliers `[16, 32, 64, 96, 128]` → 64 ; faux modèle sans troncature → `None` |
| `summarize(par_question)` | Moyennes par k, par type, et intervalle du recall@5, pour une variante | Un jeu de 4 questions à valeurs connues : moyennes exactes |
| `render_markdown(resultats)` | Tableau pour `$GITHUB_STEP_SUMMARY` : une ligne par variante (nombre de chunks, longueur médiane en caractères, recall@1, @3, @5 avec intervalle, @10, part de chunks plus longs que la limite de troncature) | Les 4 variantes présentes ; intervalle affiché ; limite de troncature absente → « non détectée » |
| Test sur données réelles | Aucune ancre coupée par aucun découpage | `anchor_coverage` sur `build_variants(load_pages(...))` et `data/questions.json` réels, pour les 4 variantes : liste vide (pas de `skip`) |

- Si le test sur données réelles échoue : lister les ancres coupées dans le rapport, **ne pas modifier** `data/questions.json` ni les paramètres de découpage, et s'arrêter sur ce point (« Bloqué : ancres coupées »).
- Ordre : tests (rouge), puis le code (vert).
- Critère : `.claude/check.sh` passe.

### T5 : Points d'entrée `rag/build_index.py` et `rag/eval_retrieval.py` (partie exécutable)

- `python -m rag.build_index --embedder fake|fastembed --out results/index` : charge `data/corpus/pages.jsonl`, construit les 4 variantes, affiche le plan (« appels API : 0 (embeddings locaux) », nombre de textes par variante, `estimated_tokens` n'a pas de sens ici : ne pas l'inventer), encode, écrit `results/index/<variante>.sqlite`, affiche pour chaque variante : nombre de chunks, longueur minimale, médiane, maximale (en caractères), durée d'encodage en secondes.
- `python -m rag.eval_retrieval --embedder fake|fastembed --index results/index --questions data/questions.json --out results/retrieval-eval.json` : encode les questions, interroge chaque index, calcule recall@k par question et par variante, écrit le JSON (par variante : recall par question et par k, moyennes, intervalle, liste des questions à recall@5 < 1) et le Markdown du tableau (vers `$GITHUB_STEP_SUMMARY` s'il existe, sinon stdout). Il exécute aussi `effective_word_limit` (texte de référence : les 800 premiers mots du corpus ; paliers 16, 32, 64, 96, 128, 192, 256, 384, 512, 768) et la part des chunks de chaque variante qui dépasse cette limite en mots.
- **Avec `--embedder fake`**, le résumé commence par la ligne « EMBEDDINGS FACTICES : recall sans valeur, essai de la chaîne seulement ».
- **Essai de bout en bout en local avec `--embedder fake`** sur les vraies données : le lancer, coller les 15 premières lignes du résumé dans le rapport. Aucun téléchargement de modèle.
- Critère : l'essai passe sans erreur ; `.claude/check.sh` passe ; `results/index/` n'apparaît pas dans `git status`.

### T6 : `.github/workflows/index.yml`

- Déclencheurs : `workflow_dispatch` et `pull_request` avec filtre de chemins `rag/**`, `data/**`, `pyproject.toml`, `uv.lock`, `.github/workflows/index.yml`. Raison du `pull_request` : un workflow lancé à la main n'apparaît qu'une fois présent sur la branche par défaut ; avec ce déclencheur le résultat arrive dans la PR. Aucun secret n'est nécessaire, donc aucun risque pour une PR venant d'un fork.
- `permissions: contents: read`. `timeout-minutes: 15`. Un job, `runs-on: ubuntu-latest`.
- Étapes : `actions/checkout`, installation de `uv`, `uv python install 3.12`, `uv sync --group embed`, **sonde** (une ligne : `uv run python -c` qui vérifie que le chargement de `sqlite-vec` fonctionne et affiche la version de `sqlite3`), restauration du cache de `.cache/fastembed` (`actions/cache`, clé contenant le nom du modèle), `uv run python -m rag.build_index --embedder fastembed --out results/index`, `uv run python -m rag.eval_retrieval --embedder fastembed --index results/index --questions data/questions.json --out results/retrieval-eval.json`, puis `actions/upload-artifact` de `results/index/*.sqlite` et de `results/retrieval-eval.json` (avec `if: always()` et `if-no-files-found: warn`).
- **Versions des actions :** reprendre celles de `.github/workflows/quota-probe.yml` pour `checkout`, `setup-uv` et `upload-artifact` ; pour `actions/cache`, lire la version majeure actuelle sur la page officielle du dépôt de l'action et l'écrire dans le rapport avec l'URL et la date de lecture (ne pas l'écrire de mémoire).
- Mesures à faire apparaître dans les journaux du job (pour T7) : durée du téléchargement du modèle, taille du dossier `.cache/fastembed` après téléchargement (`du -sh`), durée d'encodage par variante, durée totale du job.
- Critère : relire le YAML à la main (indentation, clés) ; ne pas ajouter de dépendance pour le valider. Écrire « non validé par GitHub » dans le rapport tant qu'aucun run n'a eu lieu.

### T6bis : Rapport de T0 à T6, puis arrêt

Remplir le rapport. Ne pas lancer T7 dans cette session.

### T7 : Seconde session, après le run réel (seulement si l'artefact existe)

Prérequis : `results/retrieval-eval.json` téléchargé par Mathis (`gh run download`). Sinon : « Bloqué : pas de run ».
- Lire le JSON avec un script d'agrégation (règle « Lecture des données » de `CLAUDE.md`, 20 lignes de sortie au plus).
- Créer `docs/method.md` avec une section « Retrieval (M1) » : le tableau comparatif des 4 variantes (nombre de chunks, longueur médiane, recall@1, @3, @5 avec intervalle, @10, part des chunks tronqués), la limite de troncature observée, les durées et tailles mesurées sur le runner, et trois phrases au plus de lecture honnête : quelle variante est la meilleure à k = 5, et si l'écart avec la suivante dépasse les intervalles (sinon écrire « dans le bruit »). Aucune conclusion sur le français du modèle au-delà de ce que les chiffres montrent.
- Dans le rapport : la liste des questions à recall@5 < 1 pour la meilleure variante (identifiants seulement).

## Actions de Mathis (hors exécutant)

Ouvrir la PR (le workflow se lance tout seul grâce au déclencheur `pull_request`), télécharger l'artefact (`gh run download`), relire le tableau avec l'architecte, puis fusionner : voir le message de la session d'architecture.

## Critères d'acceptation

- [ ] T0 à T6 : `.claude/check.sh` passe, sortie collée ; sorties rouges initiales collées pour T2, T3 et T4.
- [ ] Sonde `sqlite-vec` réussie en local (3 lignes collées).
- [ ] Test sur données réelles : aucune ancre coupée dans les 4 variantes.
- [ ] Essai de bout en bout avec `--embedder fake` réussi ; `fastembed` n'est pas installé en local (`uv pip list` ne le montre pas).
- [ ] `.venv` mesuré avant et après ; poids de chaque dépendance ajoutée.
- [ ] YAML de `index.yml` relu, version de `actions/cache` sourcée et datée.
- [ ] T7 : le tableau de `docs/method.md` vient d'un vrai run ; chaque chiffre est défini (ce qu'il mesure).
- [ ] 0 appel API.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T0 (dépendances, sonde `sqlite-vec`)
- [ ] T1 (`rag/config.py`)
- [ ] T2 (`rag/chunking.py`, rouge puis vert)
- [ ] T3 (`rag/embeddings.py`, `rag/store.py`, rouge puis vert)
- [ ] T4 (`rag/eval_retrieval.py` fonctions pures, test sur données réelles)
- [ ] T5 (points d'entrée, essai factice de bout en bout)
- [ ] T6 (workflow ; YAML relu, non validé par GitHub tant qu'aucun run)
- [ ] T6bis (ce rapport)
- [ ] T7 (après le run)

**Fichiers créés ou modifiés :**

**Commandes de test et sorties (rouge puis vert) :**

**Taille de `.venv` (avant, après) et paquets ajoutés :**

**Sonde `sqlite-vec` :**

**Essai de bout en bout (`--embedder fake`, 15 premières lignes) :**

**Versions des actions GitHub (version, URL, date de lecture) :**

**Chiffres mesurés / estimations :**

**Dépendances ajoutées (nom, version, poids) :**

**Appels API consommés :**

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
