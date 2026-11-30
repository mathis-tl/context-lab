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

- [x] T1 à T5 : `.claude/check.sh` passe, sortie collée ; sorties rouges initiales collées pour T2, T3 et T5.
- [x] `data/corpus/pages.jsonl` : 68 pages, aucune manquante (ou liste justifiée), contrôles (a) à (e) dans le rapport.
- [x] Comparaison visuelle sur 3 pages au minimum, défauts notés.
- [x] `data/questions.json` : 40 questions, `check_questions` et `check_distribution` sans problème sur le vrai fichier.
- [x] Questions des pages 182 à 201 : vérification visuelle anti-texte-barré notée dans le rapport.
- [ ] Taille de `.venv` mesurée avant et après `pdfplumber`.
- [x] Le PDF et `data/raw/` ne sont pas dans le dépôt (`git status` ne montre que `data/raw/.gitkeep`, prévu par T1).
- [x] 0 appel API.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :** T1, T2, T3, T5 et T6 sont faits et vérifiés (`.claude/check.sh` vert, 82 tests, dont les deux tests sur les vraies données) ; T4 est faite sauf la règle 4 de l'extraction des tableaux (case non cochée, décision attendue) ; 68 pages extraites, 40 questions valides, 0 appel API ; URL officielle à renseigner par Mathis.

**Tâches :**
- [x] T1 (squelette, dépendance `pdfplumber`)
- [x] T2 (`rag/textnorm.py`, rouge puis vert)
- [x] T3 (`rag/corpus.py`, rouge puis vert)
- [ ] T4 (sondes, extraction, contrôles (a) à (e), `SOURCE.md`) : non cochée, la règle 4 n'est pas appliquée (voir Écarts)
- [x] T5 (`rag/questions.py`, `data/questions.json`, test sur données réelles)
- [x] T6 (ce rapport)

**Fichiers créés ou modifiés :**
- Créés : `rag/__init__.py`, `rag/textnorm.py`, `rag/corpus.py`, `rag/questions.py`, `rag/extract_pdf.py` ; `tests/test_textnorm.py`, `tests/test_corpus.py`, `tests/test_questions.py`, `tests/test_data_valides.py` ; `data/corpus/pages.jsonl`, `data/corpus/SOURCE.md`, `data/questions.json`, `data/raw/.gitkeep`.
- Modifiés : `.gitignore` (ligne 18 `data/raw/*`, ligne 19 `!data/raw/.gitkeep`), `pyproject.toml` (groupe `extract`), `uv.lock`, `specs/M1a-corpus.md` (ce rapport et les cases), `data/corpus/SOURCE.md` (ligne « Part du document » : 273 lu, au lieu de 276 non lu).
- Non touchés : `rules.md` (déjà modifié au début de la session, ni lu ni modifié ici), `Mathis.md` (non suivi, préexistant). Le PDF source n'est pas dans le dépôt. Rien n'est commité.

**Commandes de test et sorties (rouge puis vert) :**
Les sorties rouges de T2, T3 et T5 ne sont pas relancées (le code existe déjà) : elles sont copiées de la transcription de la session (lignes du fichier jsonl : 149, 188, 588 et 698). Le vert intermédiaire de T3 (`pytest tests/test_corpus.py`, « 26 passed in 0.02s », ligne 604) figure aussi dans la transcription. Le vert final a été relancé dans cette passe avec `.claude/check.sh`.

```
Rouge T2 (tests/test_textnorm.py, avant rag/textnorm.py ; transcription, ligne 149) :
E   ModuleNotFoundError: No module named 'rag.textnorm'
ERROR tests/test_textnorm.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.05s

Rouge T3, premier passage (tests/test_corpus.py, avant rag/corpus.py ; ligne 188) :
E   ModuleNotFoundError: No module named 'rag.corpus'
ERROR tests/test_corpus.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.06s

Rouge T3, second passage (rag/corpus.py présent, a_une_lettre absent ; ligne 588) :
E   ImportError: cannot import name 'a_une_lettre' from 'rag.corpus' (/Users/mathistelle/context-projet/rag/corpus.py)

Rouge T5 (tests/test_questions.py, avant rag/questions.py ; une seule exécution, ligne 698) :
E   ModuleNotFoundError: No module named 'rag.questions'
ERROR tests/test_questions.py
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.06s

Vert final, relancé : .claude/check.sh
All checks passed!
........................................................................ [ 87%]
..........                                                               [100%]
82 passed in 0.08s
exit=0
```

**Taille de `.venv` (avant, après) et paquets ajoutés :**
- Après : `du -sh .venv` = 74M, mesuré dans cette passe.
- Avant : 31 Mo, valeur de la spec (à M0), non remesurée ici : le critère « avant et après » reste non coché.
- Écart non expliqué : 31 + 40,12 Mo = 71 Mo, contre 74 Mo mesurés. Hypothèse non vérifiée : `du` compte les blocs disque et les caches `__pycache__`.
- Paquets ajoutés (8, diff de deux listes `pip`/`uv` avant et après) : cffi, charset-normalizer, cryptography, pdfminer.six, pdfplumber, pillow, pycparser, pypdfium2.

**Résultats des sondes et contrôles de T4 :**
- **Sonde 1 (mapping).** Sur PDF 4 (6 et 7), PDF 66 (130 et 131) et PDF 92 (182 et 183), la règle `2k-2` (gauche) et `2k-1` (droite) est confirmée. Confirmée aussi à l'image sur PDF 62 (123), PDF 63 (124 et 125), PDF 100 (198 et 199), PDF 101 (200) et PDF 137 (272 et 273). Lectures aberrantes de la sonde : PDF 59 gauche « 11 » (page 116, hors plage), PDF 62 gauche « 12 » (le grand « 12 » de la photo de titre de Loi 12, vu à l'image), PDF 63 droite « 12 » (page 125, probablement les chiffres des illustrations). La règle de parité reste la référence ; la lecture du coin n'est qu'un contrôle.
- **Sonde 2 (polices).** Corps : Cambria 9,0 pt. Titres et libellés : Roag-Bold, Roag-ExtraBold, Roag-Black, à 8,5 / 9,0 / 9,5 / 10,0 / 14,5 pt. Titres de Loi : Roag-UltraLight 33,0 pt. Folio et pied : Roag-Regular 6,0 pt. Gras retenu : nom contenant « bold », « black » ou « heavy » (Semibold est couvert par « bold »).
- **Extraction.** 68 pages, 1 509 lignes, `pages.jsonl` de 124,5 Ko (127 450 octets).
- **(a) Pages.** 68 écrites, 68 distinctes, aucune manquante, aucune en trop (45 + 23 = 68).
- **(b) Styles de titres** (taille arrondie, gras, niveau attribué, nombre de lignes) :

| Taille | Gras | Niveau | Lignes |
|---|---|---|---|
| 45,0 pt | non | 1 | 6 |
| 33,0 pt | non | 2 | 13 |
| 14,5 pt | oui | 3 | 5 |
| 9,5 pt | oui | 3 | 3 |
| 9,0 pt | oui | 3 | 142 |
| 8,5 pt | oui | 3 | 4 |

Corps (niveau 0, total 1 336 lignes) : 9,0 pt non gras 1 273 ; 9,0 pt gras 55 ; 8,5 pt non gras 5 ; 10,0 pt gras 2 ; 5,0 pt non gras 1. Mesure relancée dans cette passe avec `extraire` sur le PDF : mêmes totaux que le tableau.

Exemples (2 par niveau) : niveau 0, « Être en position de hors-jeu n’est pas une infraction. » (p117) et « Un joueur est en position de hors-jeu si : » (p117) ; niveau 1, « Loi » (p122) et « Loi » (p138) ; niveau 2, « Hors-jeu » (p117) et « Fautes » (p123) ; niveau 3, « 1. Position de hors-jeu » (p117) et « 2. Infraction de hors-jeu » (p117).

- **(c) Comparaison visuelle.**
  - p126 (Loi 12, PDF 64) : conforme à l'image.
  - p144 (Loi 14, PDF 73) : texte correct ; le soulignement de la page 145 n'est pas extrait (visuel seulement).
  - p182 (modifications, PDF 92) : le « six » barré est extrait comme texte normal (« six huit » côte à côte) ; en-têtes de tableau au niveau 3 ; ligne 4 illisible (« ainsLi éqgueen ld’éen oncé… ») ; cellules non remises en ordre (règle 4, voir Écarts).
  - Pages photo vues à l'image, sans texte : p121 (PDF 61), p149 (PDF 75), p201 (PDF 101). p122 (PDF 62) : titre de Loi, une seule ligne.
- **(d) Niveaux.** 0 : 1 336 ; 1 : 6 ; 2 : 13 ; 3 : 154 ; total 1 509.
- **(e) Poids.** `pages.jsonl` : 124,5 Ko.
- **Défauts relevés, non corrigés :**
  1. Titres de Loi éclatés : « Loi » seul au niveau 1 (6 lignes), « Fautes » seul au niveau 2 ; le numéro et le titre complet ne sont pas dans le texte extrait.
  2. Niveau 3 imprécis : 113 des 154 lignes n'ont pas de numéro ; ce sont des libellés de tableau (« Pas main », « Main ») et des intertitres en gras.
  3. Cellules de tableau mélangées sur une ligne (p148, p182).
  4. Texte barré lu comme texte normal (p182, « six huit ») ; texte souligné invisible (p145).
  5. Lignes illisibles : 15 repérées, non exhaustif (p124 i9, p127 i8, p128 i20, p129 i19, p130 i15, p131 i14, p131 i25, p134 i4, p136 i5, p139 i4, p139 i11, p144 i18, p146 i10, p200 i0, p200 i1), plus p182 i4. Aucune ancre n'est sur les 15 lignes listées (vérifié).
  6. Chiffres décoratifs lus comme texte : p125 « 11 » (i2) et « 1111 » (i6), numéros sur les shorts des figures.
  7. Pages à 0 ou 1 ligne : 121, 149, 201 vues à l'image (photos) ; 122 titre de Loi ; 138, 142, 150, 153, 154, 157, 158, 161 non vérifiées à l'image.

**Questions des pages 182 à 201 : vérification visuelle :**
- Les ancres des pages 179 à 201 sont toutes sur les pages 198, 199 et 200. Aucune ancre sur 179 à 197 ni sur 201 (photo sans texte).
- 8 questions ont une ancre dans 179 à 201 (seuil de 8, atteint exactement) : q23, q24, q25, q30, q31, q32, q33, q38. Il y a 10 ancres au total : p198 (q30, q32, q38), p199 (q33), p200 (q23, q24, q25, q31, q32, q33).
- Vérification : PDF 100 (pages 198 et 199) et PDF 101 (pages 200 et 201) ouvertes avec `Read`. Les 10 ancres sont dans des blocs « Explication » en texte normal : ni barrées, ni soulignées.
- Non vérifié : le texte des questions au-delà de leurs ancres. Les pages 184 à 197 n'ont pas été ouvertes, car elles ne portent aucune ancre.

**Chiffres mesurés / estimations :**
- Mesurés : 68 pages (45 + 23), 1 509 lignes, 124,5 Ko (127 450 octets) ; 139 pages PDF ; 40 questions (25 `single`, 15 `multi`), 55 ancres dont 38 distinctes ; 8 questions dans 179 à 201 ; `.venv` 74 Mo ; 8 paquets ajoutés, 40,12 Mo ; `check.sh` : 82 tests.
- Dernier folio lu : 273 (PDF 137, à droite). Les pages PDF 138 (photo pleine page) et 139 (couverture arrière) n'ont pas de folio.
- Part du document : 68 / 273 = 24,9 % (calcul). Si la photo PDF 138 porte deux pages non numérotées (274 et 275), 68 / 275 = 24,7 % : non établi.
- Estimation non mesurée : `.venv` avant (31 Mo, valeur de la spec).
- Corrigé : le « 276 » de SOURCE.md n'avait pas été lu ; il est remplacé par 273.
- Ancres : 16 ancres servent à 2 ou 3 questions (33 occurrences), donc 38 passages distincts pour 40 questions (mesuré).

**Dépendances ajoutées (nom, version, poids) :**
- `pdfplumber` 0.11.11, groupe `extract` seulement (lecture du PDF, prévue par la spec, licence MIT) : 192 Ko.
- Tirées par pdfplumber (poids mesuré : somme des fichiers installés) : `pdfminer.six` 20260107, 8 352 Ko ; `pypdfium2` 5.15.2, 8 036 Ko ; `pillow` 13.0.0, 11 687 Ko ; `cryptography` 50.0.2, 10 753 Ko ; `cffi` 2.1.1, 602 Ko ; `charset-normalizer` 3.5.3, 1 209 Ko ; `pycparser` 3.12, 256 Ko.
- Total des 8 paquets : 41 087 Ko (40,12 Mo). Rien n'est ajouté aux `dependencies` d'exécution.

**Appels API consommés :** 0. Aucun appel réseau ni LLM : extraction locale, tests locaux.

**Écarts avec la spec et raisons :**
1. **T4, étape 4 (colonnes et tableaux) non appliquée.** Les tableaux (p148, p182) sont lus ligne par ligne, sans séparation à l'abscisse du milieu. Raison : la spec ne dit pas comment détecter qu'une moitié de page a deux colonnes (seuil, marge) ; je n'ai pas tranché à la place de l'architecte. Conséquence : T4 n'est pas cochée.
2. **`data/corpus/SOURCE.md`, part du document.** La passe précédente avait écrit « 276 » sans le lire (estimation). Corrigé : 273, dernier folio lu (PDF 137). Les pages PDF 138 et 139 n'ont pas de folio.
3. **Critère « `.venv` avant et après ».** Le « avant » n'est pas remesuré (valeur de la spec) ; critère non coché.

**Bloqué :**
Aucune tâche bloquée. Action en attente de Mathis : renseigner l'URL officielle dans `data/corpus/SOURCE.md` (ligne « À RENSEIGNER PAR MATHIS »). Décision attendue, pas un blocage : règle 4 de T4 (voir Écarts).

**Ce qui pourrait casser ensuite :**
- M1b, découpage par structure : les titres de Loi sont éclatés (« Loi » seul, niveau 1). Un découpage sur les titres séparera les Lois de leur numéro.
- Questions : 38 passages distincts pour 40 questions (16 ancres partagées). Le recall@k portera sur 38 passages, et les questions ne sont pas indépendantes. À relire avant M3.
- Répartition : le seuil de 8 questions dans 179 à 201 est atteint exactement ; retirer une question casse la règle.
- Modifications : aucune ancre sur 182 à 197. Le barré est lu comme texte normal (p182, « six huit ») ; toute question future sur ces pages doit passer par une vérification visuelle.
- Tableaux mélangés (p148, p182) : une ancre future sur ces pages peut être coupée ou brouillée.
- Lignes illisibles (15 listées, plus p182 i4, non exhaustif) : aucune ancre n'y est, mais M1b découpera le texte brut.
- Folios : la parité est vérifiée à l'image sur PDF 62, 63, 100, 101 et 137, et par lecture du coin sur PDF 4, 59, 66 et 92 ; la lecture du coin peut donner de faux numéros (voir sonde 1).
- `pages.jsonl` contient des chiffres décoratifs (p125 « 11 », « 1111 ») : bruit sans effet sur les ancres.
