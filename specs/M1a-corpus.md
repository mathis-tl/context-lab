# Spec M1a : corpus (extraits des Lois du Jeu 2026/27) et questions de retrieval

**Jalon :** M1, partie 1 sur 2. La partie 2 est `specs/M1b-index-eval.md` (chunking, embeddings, base, recall@k). Ne pas la commencer.
**Prérequis :** branche `m1-rag` (créée par la session d'architecture). Le PDF source est dans `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (22,5 Mo). Il n'est jamais copié dans le dépôt. Si le fichier est absent : « Bloqué » dans le rapport, arrêt.
**Exécutant :** petit modèle, en local. Aucun appel API, aucun LLM appelé par le code (0 appel consommé). Les questions de T5 sont rédigées par toi, l'exécutant, en lisant les extraits.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter (la session d'architecture s'en charge).

## But

Produire deux fichiers versionnés, qui servent à tout le reste du projet (M1b, M2, M3, M4) :
1. `data/corpus/pages.jsonl` : le texte des pages retenues, ligne par ligne, avec un niveau de titre.
2. `data/questions.json` : 40 questions de retrieval, chacune liée à des passages précis (« ancres ») dont la présence dans les chunks remontés sert à calculer le recall@k, quel que soit le découpage choisi.

## Décisions déjà prises (ne pas les rouvrir)

- **Thème :** Lois du Jeu 2026/27 de l'IFAB (en vigueur depuis le 1er juillet 2026), en français. Décidé par Mathis le 2026-11-29.
- **Licence :** l'avis de la page 3 du PDF dit « Reproduction ou traduction complètes ou partielles seulement avec l'autorisation spéciale de l'IFAB ». Mathis assume ce risque (extraits courts, lien vers le document officiel, aucun revenu). Conséquence pour la spec : on ne versionne que les pages retenues ci-dessous, jamais le PDF entier ni les autres pages.
- **Pages retenues (numérotation imprimée, pas l'indice dans le PDF) :** 117 à 161 (Lois 11 à 17 : hors-jeu, fautes et incorrections, coups francs, penalty, rentrée de touche, coup de pied de but, corner) et 179 à 201 (résumé et détails des modifications 2026/27). Raisons : les Lois 12 à 14 se ressemblent (distracteurs naturels pour M3), les modifications 2026/27 sont probablement inconnues du LLM (hypothèse que M3 mesurera), et le total reste une fraction du document.
- **Le PDF est en pages doubles** : chaque page du PDF en paysage contient deux pages imprimées côte à côte. Hypothèse à vérifier (ne pas la supposer) : page PDF numéro `k` (à partir de 1) contient les pages imprimées `2k-2` (gauche) et `2k-1` (droite). Constaté à l'œil par l'architecte : le PDF page 66 contient les pages imprimées 130 (gauche) et 131 (droite), et la page 4 contient 6 et 7. Le numéro imprimé est écrit dans le coin bas de chaque moitié.
- **Mise en page vue par l'architecte (à confirmer par ta sonde) :** pages des Lois : une seule colonne de texte, puces `•`, sous-titres en gras de même taille que le corps (ou à peine plus grands), pied de page en bas (numéro dans le coin, texte « Lois du Jeu 2026/27 | Loi 12 | … » au milieu), logo IFAB en haut. Pages de modifications (182 et suivantes) : bandeaux colorés, deux colonnes, cellules de tableau, et **texte barré ou souligné** (par exemple « six » barré puis « huit » ajouté) : l'extraction du texte perd le barré, donc « six huit » apparaît côte à côte. Conséquence : voir la règle des questions en T5.
- **Dépendance d'extraction :** `pdfplumber` (licence MIT), en groupe de dépendances `extract` seulement, jamais dans les dépendances d'exécution ni installée dans GitHub Actions : l'extraction se fait une fois, en local, et son résultat est versionné. Alternative non retenue : PyMuPDF (licence AGPL-3.0, à éviter dans un dépôt public).
- **Format de `data/corpus/pages.jsonl` :** une ligne JSON par page imprimée retenue, triée par numéro : `{"page": 117, "lines": [{"text": "…", "level": 0}, …]}`. `level` vaut 0 pour le corps du texte, 1 à 3 pour un titre (1 = le plus important). Les en-têtes, pieds de page et numéros de page ne sont pas gardés.
- **Format de `data/questions.json` :** liste de `{"id": "q01", "question": "…", "type": "single" | "multi", "needs": [{"page": 125, "anchor": "…"}]}`. `single` = une seule ancre ; `multi` = 2 ou 3 ancres sur des pages différentes. M3 ajoutera plus tard le champ `expected_answer`.
- **Règles d'une ancre** (vérifiées par le code, pas seulement par toi) : citation exacte (après normalisation de comparaison, voir T2) d'un passage nécessaire pour répondre ; de 25 à 60 caractères ; contenue entièrement dans **une seule ligne** de la page déclarée ; présente **une seule fois** dans tout le corpus retenu. Raison : une ancre courte et sur une seule ligne ne peut être coupée en deux par aucun découpage de M1b (le chevauchement de 120 caractères la protège).
- **Règle d'une question :** en français ; compréhensible seule (pas de « ce passage », pas de numéro de page) ; ne reprend pas plus de 5 mots consécutifs de son ancre (sinon le test de retrieval mesure la recopie de mots, pas le sens) ; porte sur un détail précis (nombre, durée, distance, condition, sanction, exception), pas sur un fait que tout amateur de football connaît.
- **Répartition des 40 questions :** 25 `single` et 15 `multi` ; au moins 3 questions par Loi (une question compte pour la Loi de chacune de ses ancres) : Loi 11 pages 117 à 122, Loi 12 pages 123 à 138, Loi 13 pages 139 à 142, Loi 14 pages 143 à 150, Loi 15 pages 151 à 154, Loi 16 pages 155 à 158, Loi 17 pages 159 à 161 ; au moins 8 questions avec une ancre dans les pages 179 à 201.
- **Règle propre aux pages 182 à 201 :** ne jamais choisir une ancre ni une question qui dépend d'un mot barré ou d'une comparaison ancien/nouveau (texte barré invisible dans l'extraction). Pour chaque question qui a une ancre dans ces pages, ouvrir l'image de la page du PDF (Read avec `pages`) et vérifier que le passage n'a pas de texte barré ; préférer les blocs « Explication » et « Texte ajouté ». Écrire dans le rapport la liste de ces questions et ce qui a été vérifié.
- **Convention de docstring** de `CLAUDE.md` pour toute fonction non triviale (rôle, entrée, comment, sortie, piège), en français.

## Tâches

### T1 : Squelette `rag/` et dépendance d'extraction

- Créer `rag/__init__.py` (vide), `data/corpus/`, `data/raw/.gitkeep` ; ajouter `data/raw/*` (sauf `.gitkeep`) au `.gitignore`.
- `pyproject.toml` : groupe de dépendances `extract = ["pdfplumber"]` (garder `dev` tel quel). Ne rien ajouter aux `dependencies`.
- `uv sync --group extract`, puis `du -sh .venv` : poids avant (31 Mo à M0) et après, et liste des paquets ajoutés. Écrire dans le rapport.
- Critère : `.claude/check.sh` passe.

### T2 : `rag/textnorm.py` (tests d'abord : rouge, puis vert)

| Fonction | Rôle | Tests (`tests/test_textnorm.py`) |
| --- | --- | --- |
| `normalize_for_match(texte)` | Forme comparable d'un texte : sert à chercher une ancre dans un chunk malgré les différences d'espaces, de casse et d'apostrophes | Majuscules/minuscules égalisées ; `l’arbitre` (apostrophe typographique) égal à `l'arbitre` ; espace insécable (` `) et fine insécable (` `) deviennent des espaces ; plusieurs espaces ou retours à la ligne deviennent un seul espace ; trait d'union conditionnel (`­`) supprimé ; accents conservés (forme NFC) ; chaîne vide → chaîne vide ; texte avec espaces en début/fin → rogné |

- Ordre : écrire les tests, les lancer (rouge : coller la sortie dans le rapport), écrire le code, relancer (vert).

### T3 : `rag/corpus.py` : fonctions pures (tests d'abord)

Aucune de ces fonctions n'importe `pdfplumber` (pour que `.claude/check.sh` les teste sans le groupe `extract`).

| Fonction | Rôle | Tests (`tests/test_corpus.py`) |
| --- | --- | --- |
| `parse_folio(mot)` | Lit un numéro de page imprimé dans un mot du coin bas | `"7"` → 7 ; `" 117 "` → 117 ; `"Loi"` → None ; `""` → None ; `"1000"` → None (hors 1 à 999) ; `"12a"` → None |
| `body_font_size(chars_par_taille)` | Taille de police du corps du texte : la plus fréquente, pesée par nombre de caractères | `{9.0: 500, 12.0: 40}` → 9.0 ; dictionnaire vide → None ; ex æquo → la plus petite |
| `is_heading(size, bold, n_chars, body_size)` | Dit si une ligne est un titre | Taille ≥ corps + 1 pt → titre ; ligne entièrement en gras de ≤ 100 caractères → titre ; ligne en gras de 140 caractères → corps ; ligne normale de taille égale au corps → corps |
| `rank_heading_styles(styles)` | Associe chaque style de titre (taille arrondie à 0,5 pt, gras oui/non) à un niveau 1 à 3 : plus grande taille d'abord, gras avant non-gras à taille égale ; au-delà de 3 styles, les plus petits prennent le niveau 3 | 1 style → niveau 1 ; 2 styles → 1 et 2 ; 5 styles → niveaux 1, 2, 3, 3, 3 ; liste vide → dictionnaire vide |
| `select_pages(pages, plages)` | Garde les pages imprimées comprises dans des plages `(début, fin)` incluses ; renvoie aussi les numéros demandés mais absents | Plages `[(117,119),(179,180)]` sur 117 à 180 → 5 pages gardées ; page 118 manquante → listée ; pages triées par numéro |
| `write_pages_jsonl(pages, chemin)` et `load_pages(chemin)` | Écriture et relecture du fichier JSONL | Aller-retour identique ; accents conservés (pas d'échappement `é` : `ensure_ascii=False`) ; ligne vide ignorée à la lecture |

### T4 : `rag/extract_pdf.py`, sonde, extraction réelle

Point d'entrée : `uv run --group extract python -m rag.extract_pdf "<chemin du PDF>" --out data/corpus/pages.jsonl`. Plages retenues écrites en constante en tête du fichier.

1. **Sonde 1 (mapping)** : pour les pages PDF 4, 59, 66, 92 : imprimer (5 lignes au plus par page) la largeur, la hauteur, et les numéros imprimés lus dans le coin bas de la moitié gauche et de la moitié droite (via `parse_folio` sur les mots du bas de chaque moitié : zone des 10 % du bas). Vérifier l'hypothèse `2k-2` / `2k-1`. Si elle est fausse : écrire la règle réelle dans le rapport et l'utiliser ; ne jamais s'en passer en déduisant le numéro. Une page PDF en portrait (couverture) n'a pas de moitié : l'ignorer.
2. **Sonde 2 (polices)** : sur les pages imprimées 125, 130 et 182 : lister les couples (nom de police, taille arrondie à 0,5 pt) avec leur nombre de caractères (10 lignes au plus par page). En déduire quelles polices sont en gras (nom contenant `Bold`, `Semibold` ou équivalent : écrire ce qui est observé).
3. **Extraction** : pour chaque moitié de page dont le numéro imprimé est dans les plages : lignes via `extract_text_lines` de `pdfplumber` (vérifier le nom exact de la fonction et son paramètre `return_chars` dans la version installée), triées de haut en bas ; exclure les lignes situées dans les 8 % du haut ou du bas de la page (en-tête, pied de page, numéro). Calculer, par ligne, sa taille dominante et si tous ses caractères sont en gras ; `body_font_size` sur l'ensemble des pages retenues ; `is_heading` puis `rank_heading_styles` pour les niveaux. Écrire `pages.jsonl`.
4. **Page à deux colonnes de texte ou tableaux** (pages 182 et suivantes) : si le texte d'une moitié contient deux colonnes ou des cellules de tableau, lire chaque colonne de haut en bas, la gauche avant la droite (séparer à l'abscisse du milieu de la zone de texte), et le noter dans le rapport. Ne pas chercher mieux : l'objectif est un texte lisible dans l'ordre, pas une mise en page parfaite.
5. **Contrôles obligatoires** (résultats dans le rapport) : (a) nombre de pages écrites, pages manquantes éventuelles (doivent être vides : 117 à 161 et 179 à 201 donnent 45 + 23 = 68 pages) ; (b) tableau des styles de titres trouvés : taille, gras, niveau attribué, nombre de lignes, et 2 exemples de texte de ligne par niveau (10 lignes au plus au total) ; (c) comparaison visuelle sur 3 pages au minimum (une page de Loi 12, une page de Loi 14, une page de modifications) : ouvrir l'image de la page du PDF avec `Read` (`pages`) et la comparer aux 15 premières lignes extraites de la page imprimée correspondante ; noter chaque défaut (ordre de lecture, lignes collées ou coupées, puces, titres mal classés) sans les corriger au-delà de la règle 4 ; (d) nombre de lignes par niveau (0, 1, 2, 3) ; (e) poids de `data/corpus/pages.jsonl` en Ko.
6. **Fichier `data/corpus/SOURCE.md`** (10 à 20 lignes) : titre et édition du document, éditeur (IFAB), date d'entrée en vigueur (1er juillet 2026), citation textuelle de l'avis de reproduction, décision de Mathis du 2026-11-29 (extraits, lien, aucun revenu), pages retenues (plages imprimées), part du document (68 pages sur le nombre total de pages imprimées, lu au dernier numéro imprimé trouvé), date de l'extraction, outil et version d'extraction, et la ligne `URL officielle du document : À RENSEIGNER PAR MATHIS` (tu ne connais pas l'URL : ne pas l'inventer).
- Critère : les contrôles (a) à (e) sont dans le rapport ; `.claude/check.sh` passe.

### T5 : `rag/questions.py` (tests d'abord), puis `data/questions.json`

| Fonction | Rôle | Tests (`tests/test_questions.py`) |
| --- | --- | --- |
| `load_questions(chemin)` | Lit `questions.json` | Aller-retour ; fichier absent → erreur claire |
| `max_shared_run(question, ancre)` | Plus longue suite de mots consécutifs commune à la question et à l'ancre (mots lus après `normalize_for_match`, découpés sur tout caractère non alphanumérique) | Aucune suite commune → 0 ; 3 mots communs consécutifs → 3 ; mots communs mais non consécutifs → 1 |
| `check_questions(questions, pages)` | Liste les problèmes (liste de textes, vide si tout va bien) selon les règles d'ancre et de question de « Décisions » | Un test par règle : identifiant dupliqué ; ancre introuvable ; ancre présente deux fois ; ancre à cheval sur deux lignes ; ancre de 24 ou 61 caractères ; ancre introuvable sur la page déclarée ; question qui recopie plus de 5 mots ; `single` avec deux ancres ; `multi` avec une ancre ou deux ancres sur la même page ; un jeu valide → liste vide |
| `check_distribution(questions)` | Vérifie la répartition (40 questions, 25 `single`, 15 `multi`, au moins 3 par Loi, au moins 8 avec une ancre dans 179 à 201) | Chaque règle violée est signalée ; un jeu conforme → liste vide |

- Ordre : tests (rouge, sortie collée), puis le code (vert).
- Puis écrire `data/questions.json` : 40 questions respectant toutes les règles de « Décisions », en lisant le texte de `pages.jsonl` (lecture par script ou par morceaux de 100 lignes au plus ; pas de lecture intégrale : règle « Lecture des données » de `CLAUDE.md`). Pour chaque question, choisir l'ancre en la copiant depuis une ligne de `pages.jsonl`, pas de mémoire.
- Lancer `check_questions` et `check_distribution` sur le vrai fichier ; corriger les questions jusqu'à zéro problème. Ajouter `tests/test_data_valides.py` : un test qui exécute ces deux vérifications sur `data/questions.json` et `data/corpus/pages.jsonl` réels (pas de `skip`).
- Critère : `.claude/check.sh` passe, y compris ce test sur les vraies données.

### T6 : Rapport, puis arrêt

Remplir le rapport. Ne pas commencer M1b.

## Actions de Mathis (hors exécutant)

- Ouvrir `data/corpus/pages.jsonl` par morceaux (ou lancer la sonde de la règle « Lecture des données ») et vérifier avec le PDF 3 pages au choix : le texte est-il lisible et dans le bon ordre ?
- Relire au moins 10 questions de `data/questions.json` (l'architecte donnera les identifiants) : la question a-t-elle un sens seule ? la réponse est-elle bien dans l'ancre ? n'est-elle pas devinable sans lire ?
- Renseigner l'URL officielle dans `data/corpus/SOURCE.md`.

## Critères d'acceptation

- [ ] T1 à T5 : `.claude/check.sh` passe, sortie collée ; sorties rouges initiales collées pour T2, T3 et T5.
- [ ] `data/corpus/pages.jsonl` : 68 pages, aucune manquante (ou liste justifiée), contrôles (a) à (e) dans le rapport.
- [ ] Comparaison visuelle sur 3 pages au minimum, défauts notés.
- [ ] `data/questions.json` : 40 questions, `check_questions` et `check_distribution` sans problème sur le vrai fichier.
- [ ] Questions des pages 182 à 201 : vérification visuelle anti-texte-barré notée dans le rapport.
- [ ] Taille de `.venv` mesurée avant et après `pdfplumber`.
- [ ] Le PDF et `data/raw/` ne sont pas dans le dépôt (`git status` ne les montre pas).
- [ ] 0 appel API.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T1 (squelette, dépendance `pdfplumber`)
- [ ] T2 (`rag/textnorm.py`, rouge puis vert)
- [ ] T3 (`rag/corpus.py`, rouge puis vert)
- [ ] T4 (sondes, extraction, contrôles (a) à (e), `SOURCE.md`)
- [ ] T5 (`rag/questions.py`, `data/questions.json`, test sur données réelles)
- [ ] T6 (ce rapport)

**Fichiers créés ou modifiés :**

**Commandes de test et sorties (rouge puis vert) :**

**Taille de `.venv` (avant, après) et paquets ajoutés :**

**Résultats des sondes et contrôles de T4 :**

**Questions des pages 182 à 201 : vérification visuelle :**

**Chiffres mesurés / estimations :**

**Dépendances ajoutées (nom, version, poids) :**

**Appels API consommés :**

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
