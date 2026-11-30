# Spec M1a4 : géométrie verticale des caractères (barré, puces, bas de page)

**Jalon :** M1, correction de la partie 1, suite de `specs/M1a3-extraction.md` (lire son rapport : état de départ). La partie 2 (`specs/M1b-index-eval.md`) attend la fin de celle-ci. Ne pas la commencer.
**Prérequis :** branche `m1-rag` ; `.claude/check.sh` vert au départ (160 tests au 2026-11-29). Le PDF est dans `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (jamais copié dans le dépôt).
**Exécutant :** petit modèle, en local. 0 appel API, aucune dépendance nouvelle.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter.

## Pourquoi cette spec (mesures de l'architecte, 2026-11-29, lecture seule)

Le blocage « barré » de M1a3 (« le trait de “six” est à 16,2 pt de la ligne de texte ») a une cause que le rapport ne pouvait pas voir : **la position verticale `top` d'un caractère dans `pdfplumber` ne donne pas la même hauteur visuelle selon la police.** Mesures :

1. Page 182, mot « six » (Cambria 9 pt) : `top` = 378,9 pt, mais la ligne de base du caractère (`page.height − char["matrix"][5]`) = 365,7 pt, et le trait de barré est à 362,7 pt, c'est-à-dire 3,0 pt au-dessus de la ligne de base (0,33 × la taille de police : la hauteur d'un barré normal). Le rendu image confirme : « six » est barré, « huit » souligné. Le trait de « huit » est à 367,0 pt, soit 1,3 pt sous la ligne de base : un soulignement normal.
2. L'écart `top − ligne de base` dépend de la police (échantillon des pages 117, 123, 131, 182, 199) : Cambria +13,2 pt ; Cambria-Bold −6,3 ; Cambria-Italic −6,5 ; Roag-Bold et Roag-ExtraBold −7,2 ; Roag-Regular −7,2 / −6,8 / −4,8. L'écart entre Cambria et Cambria-Bold fait donc 19,5 pt.
3. Conséquences probables, à confirmer par la sonde de T1 : (a) le barré ne se rattache pas (p182 « six », p199 « quatre », p200 « annihilation d'une ») ; (b) des puces « • » (autre police, 95 lignes seules avant M1a3 T5, 11 après) tombent hors de leur ligne, d'où les puces « en trop » ou « absentes » de p117, p124, p144, p198, p200 que la fusion « avec la ligne suivante » de M1a3 T5 déplace au lieu de les placer ; (c) des lignes basses sont coupées par `MARGE_BAS` (« de but. » p139, « a stoppé le jeu ; » p131, « de réparation). » p132, « (…) » p199), parce que `bottom` dépend aussi de la police.

Ce que cette spec ne fait pas : réécrire le regroupement en lignes (`split_overlapping_fonts` reste tel quel).

## Décisions déjà prises (ne pas les rouvrir)

- **Référence verticale :** on teste d'abord (T1) si la ligne de base `base = page.height − char["matrix"][5]` corrige les trois défauts. On ne l'adopte que pour un défaut dont le contrôle d'acceptation passe.
- **Règle de barré, mesurable (bandes relatives à la ligne de base et à la taille `s` du caractère) :** trait horizontal de largeur de trait entre 0,75 et 1,25 pt ; il est un **barré** pour un caractère si `base − 0,55·s ≤ y_trait ≤ base − 0,15·s` et si le centre horizontal du caractère est dans `[x0_trait − 0,5 ; x1_trait + 0,5]` ; il est un **souligné** si `base − 0,05·s ≤ y_trait ≤ base + 0,45·s` (ignoré). Écriture du barré : `~~texte~~` (les caractères barrés consécutifs d'une ligne, espaces entre deux caractères barrés comprises, forment un seul groupe). Le texte souligné est du texte normal (il est « ajouté », donc en vigueur).
- **Puces :** un caractère `•` appartient à la ligne dont la ligne de base est à moins de 1,5 pt de la sienne ; il est écrit en tête de cette ligne (`• ` + texte). Les puces fusionnées « avec la ligne suivante » (`fusionner_puces`, M1a3 T5) ne sont conservées que pour les puces qu'aucune ligne ne reçoit.
- **Bas de page :** la limite est un seuil sur la ligne de base, mesuré en T1 (voir sa règle), pas un pourcentage de `bottom`.
- **Aucune correction manuelle de texte.** Aucune dépendance. Docstrings au format de `CLAUDE.md` (Rôle, Entrée, Comment, Sortie, Piège), en français. Tests d'abord, sortie rouge **collée** dans le rapport.

---

### T1 : sonde géométrique (rien n'est corrigé)

Script jetable dans `$CLAUDE_JOB_DIR/tmp/`, 20 lignes de sortie au plus par sonde. Pour chaque caractère : `base = page.height − char["matrix"][5]`.

**Sonde G1 (écart par police).** Sur les 68 demi-pages : par police (nom sans préfixe de sous-ensemble), nombre de caractères, valeurs distinctes de `top − base` arrondies à 0,1 pt (5 au plus), et pour chaque police si l'écart est constant (écart maximal − écart minimal ≤ 0,3 pt). **Contrôle :** Cambria +13,2 ; Cambria-Bold −6,3 (écarts ci-dessus). Écart plus grand : le noter, ne pas conclure.

**Sonde G2 (barrés).** Appliquer la règle de barré avec `base` sur les 68 pages. Imprimer : nombre de traits de largeur 0,75 à 1,25 pt, nombre classés barré, souligné, sans caractère recouvert ; et chaque groupe barré (page, texte, 20 au plus). **Contrôles d'acceptation (attendus barrés) :** p182 « six » ; p199 « quatre » et « susceptibles de changer le cours du match » ; p200 « annihilation d'une » et « pas de deuxième carton jaune ». Puis **relire à l'image tous les groupes détectés en dehors de ces cinq** (15 au plus ; au-delà, les 15 premiers par page) : pour chacun « vraiment barré » ou « faux positif ». (Détections douteuses de M1a3, à trancher : p183 « pasde », « avertissement », « dixsecondesaprès… ».)
**Porte barré :** les cinq contrôles passent **et** 0 faux positif sur les groupes relus → T2. Sinon « Bloqué : barré » avec les sorties, sans T2.

**Sonde G3 (puces).** Sur les 68 pages : nombre de caractères `•` ; pour chacun, le nombre de lignes de texte de la page dont la ligne de base est à moins de 1,5 pt de la sienne (on attend 1) ; répartition (0, 1, 2 ou plus). Imprimer 10 cas à 0 ou 2 et plus (page, position x, début du texte voisin). **Porte puces :** au moins 98 % des `•` ont exactement 1 ligne à 1,5 pt → T3. Sinon « Bloqué : puces » avec la répartition.

**Sonde G4 (bas de page).** Sur les 68 pages : pour les lignes de corps de texte (toutes les lignes gardées par l'extraction actuelle plus les 4 lignes connues coupées : p139 « de but. », p131 « a stoppé le jeu ; », p132 « de réparation). », p199 « (…) ») : la plus grande `base`, par page ; pour les pieds de page (lignes sous `0,95 × hauteur` d'après `top`, texte = numéro ou en-tête répété sur ≥ 5 pages) : la plus petite `base`. Imprimer : maximum de `base` des lignes de corps sur tout le corpus, minimum de `base` des pieds de page, écart. **Seuil :** milieu de l'écart ; **porte bas de page :** écart ≥ 6 pt → T4. Sinon « Bloqué : bas de page ». Si « a stoppé le jeu ; » (p131) n'est pas retrouvé par `pdfplumber` du tout (aucun caractère), le dire (voir T4).

Critère : G1 à G4 dans le rapport avec leurs chiffres.

### T2 : barré (tests d'abord ; seulement si la porte barré passe)

Fonction nouvelle dans `rag/extract_pdf.py` : `marquer_barres(chars, traits, hauteur)`.
- Entrée : `chars` = liste de caractères (`text`, `x0`, `x1`, `size`, `matrix`) d'une page ; `hauteur` (float, pt, > 0) ; `traits` = liste de traits horizontaux (`x0`, `x1`, `top`, `linewidth`) de la page.
- Sortie : liste de booléens de même longueur que `chars` (caractère barré ou non).

| Test | Attendu |
| --- | --- |
| Caractère taille 9, ligne de base 100, trait à 97, largeur de trait 1,0, recouvrant | barré |
| Même caractère, trait à 101,3 (souligné) | non barré |
| Même caractère, trait à 97, largeur 0,5 | non barré |
| Trait à 97 mais à côté horizontalement | non barré |
| Trait à 90 (plus haut que 0,55 × taille) | non barré |
| Aucun trait | tous non barrés |
| Liste de caractères vide | liste vide |

Fonction `ecrire_ligne_avec_barres(chars, barres)` (rôle : écrire le texte d'une ligne avec les groupes barrés encadrés par `~~`) :

| Test | Attendu |
| --- | --- |
| « six » entièrement barré, au milieu de « de six huit » | `de ~~six~~ huit` |
| « pas de » barré (espace entre deux mots barrés) | une seule paire : `~~pas de~~` |
| Ligne entière barrée | `~~ligne entière~~` |
| Aucun barré | texte inchangé |
| Espace de fin non barrée après un groupe | l'espace reste hors des `~~` |

- Intégration dans l'extraction, ré-extraction, puis **contrôles sur données réelles** (tests dans `tests/test_data_valides.py`) : p182 contient `~~six~~` ; p200 contient une ligne avec `~~` et « annihilation » ; aucune ligne avec `~~` sur les pages sans trait de 1,0 pt (liste des pages avec `~~`, comptage par page, 20 lignes au plus) ; `~~` n'est présent nulle part avant l'extraction (vérifié sur la version d'avant, sinon « Bloqué »).
- Relire à l'image les pages 182, 198, 199, 200 : une phrase par page, « conforme » ou les écarts de barré.
- Les ancres passent. **Si une ancre de `questions.json` tombe sur du texte barré :** « Bloqué : ancre qNN » avec page et ligne, sans la modifier.
- Critère : `.claude/check.sh` vert.

### T3 : puces (tests d'abord ; seulement si la porte puces passe)

Fonction nouvelle dans `rag/corpus.py` : `ligne_de_puce(base_puce, bases_lignes, tolerance=1.5)`.
- Entrée : `base_puce` (float, pt) ; `bases_lignes` (liste de float, pt, ligne de base de chaque ligne de la page, dans l'ordre de lecture) ; `tolerance` (float > 0, pt).
- Sortie : indice de la ligne dont la base est la plus proche de `base_puce` si l'écart ≤ `tolerance`, sinon `None`. Égalité : l'indice le plus petit.

| Test | Attendu |
| --- | --- |
| Puce à 100, lignes à [80, 100,4, 120] | 1 |
| Puce à 100, lignes à [80, 120] | `None` |
| Puce à 100, lignes à [99,5, 100,5] | 0 (égalité de distance : indice le plus petit) |
| Écart exactement 1,5 | accepté |
| Écart 1,51 | `None` |
| Liste de lignes vide | `None` |
| `tolerance` ≤ 0 | lève `ValueError` |

- Intégration : à l'extraction, les caractères `•` sont retirés du regroupement en lignes, puis réécrits en tête de la ligne reçue (`• ` + texte, niveau de la ligne). Une puce sans ligne reçue passe par `fusionner_puces` comme avant.
- **Contrôles :** nombre de lignes dont le texte est `•` seul : avant (11) et après ; liste de celles qui restent (page, indice). Nombre de lignes commençant par `• ` avant et après. Relire à l'image **pages 117, 124, 144, 198, 200** : les « puces en trop » et « puces absentes » de M1a3 sont corrigées : une phrase par page. Les ancres passent.
- Critère : `.claude/check.sh` vert ; 0 ligne `•` seule hors cas justifié.

### T4 : bas de page (tests d'abord ; seulement si la porte bas de page passe)

- Remplacer la condition sur `bottom` dans `_lignes_de_moitie` par une condition sur la ligne de base (médiane des `base` des caractères de la ligne) : gardée si `base_ligne ≤ seuil` (seuil mesuré en G4, constante nommée `SEUIL_BASE_BAS` ou valeur relative à la hauteur de page ; dire laquelle). Garder la marge haute telle quelle.

| Test | Attendu |
| --- | --- |
| Ligne de base juste sous le seuil | gardée |
| Ligne de base exactement au seuil | gardée |
| Ligne de base au-dessus du seuil de 0,1 pt | exclue |
| Pied de page typique (base du pied de page) | exclu |
| Ligne de caractères sans `matrix` | lève `ValueError` en français |

- Ré-extraire. **Contrôles :** les 4 lignes (p139 « de but. », p131 « a stoppé le jeu ; », p132 « de réparation). », p199 « (…) ») sont présentes dans `pages.jsonl` (ou, pour p131, le cas « absente de `pdfplumber` » de G4 est documenté) ; 0 pied de page dans le corpus (lignes répétées sur ≥ 5 pages ou numéro de page seul) ; complétude à 95 % : 68 pages sur 68 à ≤ 2 % ; compter les lignes ajoutées par page (20 au plus) ; les ancres passent.
- Critère : `.claude/check.sh` vert.

### T5 : relecture finale et rapport

1. Régénérer `data/corpus-audit.md` (`uv run python -m rag.corpus --audit data/corpus-audit.md`). `PAGES_RELECTURE` doit contenir 14 pages : 117, 123, 124, 131, 132, 139, 144, 147, 148, 156, 182, 198, 199, 200 (ajouter la page 132 à la liste actuelle de 13).
2. Relire à l'image les 14 pages : par page « conforme » ou la liste précise des écarts. Compter : conformes sur 14.
3. Recalculer les chiffres du rapport M1a3 : lignes totales, lignes par niveau, lignes avec `~~`, lignes de tableau, puces seules, lignes de 3 caractères au plus.
4. Régénérer `data/questions-audit.md` ; les ancres passent ; ne pas modifier les questions.
5. Écarts connus **non corrigés par cette spec**, à rappeler dans « Ce qui pourrait casser ensuite » : ordre de lecture local de p199 et p200 (lignes sous un mauvais intertitre), mots en gras sur une ligne à part (p199), en-tête de tableau de p147 (« Issue du penalty » et « But / Pas but » sur une ligne), p131 « a stoppé le jeu ; » si G4 ne la retrouve pas.
- Critère : `.claude/check.sh` vert.

## Actions de Mathis (hors exécutant)

1. Relire `data/corpus-audit.md` sur au moins 4 pages parmi : 182, 199, 200, 117 (barré, puces).
2. Décider d'après le rapport si M1a est assez propre pour M1b.
3. Renseigner l'URL officielle dans `data/corpus/SOURCE.md`.

## Critères d'acceptation

- [ ] T1 : G1 à G4 chiffrées ; quatre portes décidées.
- [ ] T2 : cinq barrés attendus détectés, 0 faux positif relu, `~~six~~` p182 ; 4 pages relues (ou « Bloqué : barré »).
- [ ] T3 : puces seules avant / après ; 5 pages relues (ou « Bloqué : puces »).
- [ ] T4 : 4 lignes basses présentes, 0 pied de page, 68 pages à ≤ 2 % (ou « Bloqué : bas de page »).
- [ ] T5 : 14 pages relues ; chiffres recalculés.
- [ ] `.claude/check.sh` vert en fin de spec ; 0 appel API ; aucune dépendance ajoutée.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T1 (sondes G1 à G4)
- [ ] T2 (barré)
- [ ] T3 (puces)
- [ ] T4 (bas de page)
- [ ] T5 (relecture finale)

**Fichiers créés ou modifiés :**

**Commandes de test et sorties (rouge collé, puis vert) :**

**Sondes G1 à G4 (chiffres, portes) :**

**Barrés détectés, contrôles, faux positifs :**

**Puces seules avant / après :**

**Bas de page : lignes retrouvées, pieds de page, complétude :**

**Relecture des 14 pages (conformes sur 14, écarts) :**

**Chiffres mesurés / estimations :**

**Dépendances ajoutées :** aucune attendue.

**Appels API consommés :** 0.

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
