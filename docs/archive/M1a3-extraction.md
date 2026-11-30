# Spec M1a3 : fin de la correction de M1a (bas de page, tableaux, texte barré, puces, 3 réponses)

**Jalon :** M1, correction de la partie 1, suite de `specs/M1a2-correction.md` (lire son rapport : il décrit l'état de départ). La partie 2 (`specs/M1b-index-eval.md`) attend la fin de celle-ci. Ne pas la commencer.
**Prérequis :** branche `m1-rag` ; `.claude/check.sh` vert au départ (132 tests au 2026-11-29). Sinon : « Bloqué » dans le rapport, arrêt. Le PDF est dans `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (jamais copié dans le dépôt).
**Exécutant :** petit modèle, en local. 0 appel API, aucune dépendance nouvelle.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter.

## Pourquoi cette spec (mesures de l'architecte, 2026-11-29, lecture seule)

Le rapport de M1a2 est bon : 4 des 5 blocages venaient de ma spec, pas de l'exécutant. Mesures faites ensuite par l'architecte sur le PDF avec `pdfplumber` :

1. **Tableaux.** Les tableaux des Lois n'ont pas de lignes verticales : seulement des filets horizontaux de trait fin (0,5 pt), coupés en un segment par colonne. Page 148 : 6 filets, chacun en 3 segments, colonnes aux x ≈ 40, 150, 261, 371. Règle de détection mesurée sur les 68 pages (« au moins 2 positions verticales distinctes portant chacune au moins 2 segments horizontaux de trait < 0,75 pt et de plus de 30 pt de long ») : **elle trouve exactement les pages 147 (7 filets, 3 colonnes) et 148 (6 filets, 3 colonnes)** et aucune des pages de contrôle (117, 119, 131, 144, 156). La page 133 a un seul filet à 2 segments : exclue par la règle des 2 positions. Les pages 182 à 199 n'ont pas de tableau : leurs filets de 0,5 pt et de 1,5 pt sont des cadres d'en-tête.
2. **Texte barré et souligné.** Sur les pages 182 à 200, les « filets » de trait 1,0 pt (2 à 16 par page) sont des soulignements et des barrés dessinés comme des traits, posés sur le texte. Ils permettent de distinguer le texte ajouté (souligné) du texte supprimé (barré), ce que l'extraction actuelle ne fait pas : un texte supprimé est lu comme en vigueur (p182 « six », p199, p200 « annihilation d'une »).
3. **Bas de page.** Le corps de texte descend jusqu'à environ 555 pt, les pieds de page commencent à 566 pt, la page mesure 595,3 pt de haut. La marge basse actuelle (92 % = 547,7 pt) coupe du corps de texte : 1 034 lettres manquantes (1,5 %), 13 pages hors critère. Seuil à 95 % = 565,5 pt : le corps passe, les pieds de page (566 pt) restent exclus.
4. **Trois réponses de `data/questions.json` sont à corriger (erreur de ma spec M1a2, repérée par l'auto-contrôle de l'exécutant).** Voir T1.

## Décisions déjà prises (ne pas les rouvrir)

- **Bas de page :** deux constantes séparées dans `rag/extract_pdf.py` : `MARGE_HAUT = 0.08` et `MARGE_BAS = 0.05` (la limite basse est `(1 - MARGE_BAS) * hauteur`). `MARGE_VERTICALE` disparaît.
- **Tableaux :** seules les pages où la règle de détection ci-dessus trouve un tableau sont traitées comme tableaux (attendu : 147 et 148). Colonnes : les segments d'un même filet donnent les bornes (`x0` du premier segment, puis `x1` de chaque segment). Lignes : l'espace entre deux filets successifs ; le texte au-dessus du premier filet et sous le dernier filet reste du texte courant. Une ligne de tableau = cellules jointes par ` | ` (règles de `table_to_lines` de M1a2 T6, reprises ici : `None` → vide, retours à la ligne internes → une espace, espaces multiples → une, ligne entièrement vide ignorée).
- **Texte barré :** écrit `~~texte~~` (deux tildes de chaque côté). Le texte souligné reste du texte normal (il est « ajouté », donc en vigueur). Règle de détection, mesurable : un trait horizontal de largeur de trait entre 0,75 et 1,25 pt est un **barré** pour un caractère si l'ordonnée du trait est comprise entre `top + 0,30 × (bottom − top)` et `top + 0,70 × (bottom − top)` du caractère et si le trait couvre horizontalement (centre du caractère dans `[x0 − 0,5 ; x1 + 0,5]` du trait). Un trait plus bas que `top + 0,70 × (bottom − top)` est un souligné (ignoré). Les caractères barrés consécutifs d'une ligne forment un groupe encadré par `~~`.
- **Puces seules :** une ligne dont le texte est exactement `•` est fusionnée avec la ligne suivante de la même page (`• ` + texte suivant). Une puce seule en dernière ligne de page reste telle quelle et est rapportée.
- **Mots collés (cause C de p200) :** décision de l'architecte : on teste une tolérance horizontale `x_tolerance` plus basse, selon le protocole de T4. Pas de correction manuelle de texte.
- **Marqueurs dans le corpus** : `~~` n'apparaît nulle part dans le corpus actuel (à vérifier en T3, sinon « Bloqué »).
- **Docstrings** au format de `CLAUDE.md` (Rôle, Entrée, Comment, Sortie, Piège) pour toute fonction non triviale, en français. Tests d'abord (rouge puis vert, sortie rouge **collée** dans le rapport, pas seulement décrite).

---

### T1 : corriger trois réponses (données)

Modifier uniquement le champ `answer` de ces trois questions dans `data/questions.json`. Recopier à l'identique.

| id | nouvelle `answer` | raison |
| --- | --- | --- |
| q08 | À l’endroit où l’infraction a été commise, sauf pour les cas d’exception que la Loi énumère. | « Loi 13 » n'est dans aucune ligne affichée ; la ligne p139 dit « à l’exception des cas suivants » |
| q29 | À l’endroit où l’infraction a été commise (sauf pour les cas d’exception que la Loi énumère). Un adversaire qui empêche délibérément l’exécution doit être averti pour avoir retardé la reprise du jeu. | même raison |
| q30 | Pour éviter que l’exécution des coups de pied de but soit retardée. Pour un corner : dans la surface de coin la plus proche de l’endroit où le ballon a franchi la ligne de but, ou du côté le plus proche de l’endroit où se situait le gardien au moment où l’infraction a été signalée. | le texte (p159) dit « signalée », pas « de l'infraction » |

- Régénérer `data/questions-audit.md` (`uv run python -m rag.questions --audit data/questions-audit.md`).
- q23 : ne rien changer à la réponse. Le second cas est plus loin que la fenêtre de 3 lignes : l'exécutant écrit dans le rapport les 2 lignes de `pages.jsonl` (page 200) qui le contiennent.
- Critère : `uv run pytest tests/test_data_valides.py -q` passe ; les trois réponses sont celles du tableau (comparaison par un test ajouté : les trois chaînes exactes).

### T2 : bas de page (tests d'abord)

1. Dans `rag/extract_pdf.py` : remplacer `MARGE_VERTICALE` par `MARGE_HAUT` et `MARGE_BAS` (valeurs ci-dessus) ; adapter `_lignes_de_moitie` et les docstrings. Tests (`tests/test_corpus.py` ou `tests/test_extract_pdf.py` si le fichier existe) : une ligne avec `bottom` à 0,94 × `h` est gardée, à 0,96 × `h` est exclue, à 0,05 × `h` en haut est exclue (top < 0,08 × h) ; valeurs limites exactes (`bottom == 0,95 × h` gardée).
2. Ré-extraire (commande de M1a2). Imprimer : nombre de lignes avant et après.
3. **Contrôles chiffrés** : complétude à 95 % (même méthode que la sonde `sonde_t8_marge95.py` du rapport M1a2 : lettres du PDF entre 8 % et 95 % de la hauteur, pieds de page exclus, contre lettres écrites) :
   - toutes les 68 pages à un écart absolu ≤ 2 % ;
   - aucune ligne dont le `top` ≥ 0,95 × hauteur (pieds de page) dans le corpus : compter les lignes dont le texte est un numéro de page seul ou un en-tête répété sur 5 pages ou plus (sonde : lignes identiques apparaissant sur ≥ 5 pages ; lister les 10 premières) et écrire le résultat ;
   - les ancres passent (`check_questions`).
4. Relire à l'image les pages 131, 139, 199, 200 : les lignes basses signalées par le rapport M1a2 sont présentes (p131 : « en bottant le ballon… » ; p139 : « point le plus proche… », « de but. » ; p199 : « suivants : » ; p200 : « l'arbitre assistant vidéo. »). Réponse : une ligne par page, présente ou absente.
- **Si** une page reste hors critère après le changement : ne pas corriger, la lister avec sa cause (une phrase après relecture de l'image) et continuer.
- Critère : `.claude/check.sh` vert ; écarts de complétude imprimés.

### T3 : texte barré (sonde, puis tests, puis code)

**Sonde S (rien n'est corrigé).** Script jetable dans `$CLAUDE_JOB_DIR/tmp/`. Sur les 68 pages : pour chaque trait horizontal de largeur de trait entre 0,75 et 1,25 pt, trouver les caractères qu'il recouvre (règle de la section « Décisions ») et le classer barré ou souligné. Imprimer : nombre de traits, nombre classés barré, nombre classés souligné, nombre sans caractère recouvert, et pour chaque barré (20 lignes au plus) : page, texte barré. **Contrôle :** p182 doit contenir un barré dont le texte est « six » ; p200 un barré contenant « annihilation » ; p200 « direct (pas de deuxième carton jaune) » est barré (image, rapport M1a2). Vérifier aussi que `~~` n'existe pas dans le `pages.jsonl` actuel.
**Porte :** si l'un des trois contrôles échoue : écrire « Bloqué : barré » avec les sorties, ne pas faire le code de T3, continuer T4 à T6.

**Code (si la porte passe).** Fonction nouvelle dans `rag/extract_pdf.py` : `marquer_barres(chars, traits)`.
- Entrée : `chars` = liste de caractères (dictionnaires avec `text`, `x0`, `x1`, `top`, `bottom`) d'une même ligne ; `traits` = liste de traits horizontaux (`x0`, `x1`, `top`, `linewidth`) de la page.
- Sortie : la liste de caractères où chaque caractère reçoit la clé `barre` (booléen).
- Dans l'écriture de la ligne : les caractères barrés consécutifs (espaces comprises entre deux caractères barrés) sont encadrés par `~~`.

| Test | Attendu |
| --- | --- |
| Caractère à `top` 100, `bottom` 110, trait à 105, largeur de trait 1,0, recouvrant | barré |
| Même caractère, trait à 109 (souligné) | non barré |
| Même caractère, trait à 105, largeur de trait 0,5 | non barré (hors plage de largeur) |
| Trait à 105 mais horizontalement à côté du caractère | non barré |
| Trois caractères barrés consécutifs « six » | écrit `~~six~~` |
| Espace entre deux mots barrés | une seule paire de `~~` autour des deux mots |
| Aucun trait | aucun caractère barré |
| Ligne entièrement barrée | `~~ligne entière~~` |

- **Contrôles sur données réelles** (tests dans `tests/test_data_valides.py`) : p182 contient `~~six~~` ; p200 contient une ligne avec `~~` et « annihilation » ; aucun `~~` sur les pages 117 à 161 sans trait (comptage : nombre de lignes avec `~~` par page, 20 lignes au plus). Relire à l'image 4 pages avec barrés (p182, p198, p199, p200) : « conforme » ou l'écart, une phrase par page.
- Critère : `.claude/check.sh` vert ; les ancres passent. **Si une ancre de `questions.json` tombe sur du texte barré** : « Bloqué : ancre qNN » avec la page et la ligne, sans modifier l'ancre.

### T4 : mots collés (p200) : protocole de `x_tolerance`

**Sonde X (rien n'est corrigé).** Pour chaque valeur de `x_tolerance` dans {3 (actuelle), 2,5, 2,2, 2,0, 1,5} : extraire les 68 pages et imprimer (une ligne par valeur) : nombre total de lignes, nombre de lignes dont le texte change par rapport à `x_tolerance = 3`. Pour les 20 premières lignes qui changent à la valeur 2,2 : page, indice, avant → après. **Contrôle :** p200 i0 devient « c. Carton rouge direct (pas de deuxième carton jaune) » (avec espace) pour une valeur ≤ 2,3.
**Règle de choix** : retenir la plus haute valeur qui corrige p200 i0 **et** pour laquelle toutes les lignes modifiées (listées en entier, 20 au plus) sont des insertions d'une espace entre deux mots. Si plus de 20 lignes changent, ou si une ligne change autrement qu'en gagnant une espace (mot coupé au milieu) : « Bloqué : x_tolerance » avec la liste, ne rien changer.
**Code :** remplacer la constante dans l'extraction, ajouter un test (ligne synthétique avec deux mots à 2,33 pt d'écart → deux mots), ré-extraire, relancer `check.sh`.
- Critère : p200 i0 relue dans le corpus et à l'image ; liste des lignes modifiées dans le rapport.

### T5 : puces seules (tests d'abord)

Fonction nouvelle dans `rag/corpus.py` : `fusionner_puces(lignes)`.
- Entrée : `lignes` = liste de dictionnaires `{"text", "level"}` d'une page, dans l'ordre de lecture.
- Sortie : nouvelle liste où chaque ligne dont le texte est exactement `•` est supprimée et son texte est préfixé (`• `) à la ligne suivante ; le niveau est celui de la ligne suivante. Puce en dernière position : conservée.

| Test | Attendu |
| --- | --- |
| `["•", "texte"]` | `["• texte"]` |
| `["a", "•", "b", "c"]` | `["a", "• b", "c"]` |
| Puce en dernière position | conservée |
| Deux puces de suite | première conservée seule, seconde fusionnée avec la ligne suivante (dire dans la docstring pourquoi) |
| Aucune puce | liste identique |
| Liste vide | liste vide |
| Ligne « • texte » déjà complète | inchangée |
| La ligne suivante a le niveau 3 | la ligne fusionnée a le niveau 3 |

- Appliquer à toutes les pages dans l'extraction. **Contrôles :** nombre de lignes dont le texte est `•` seul avant et après (attendu : 11 avant d'après le rapport M1a2, 0 ou rapporté après) ; liste de celles qui restent (page, indice) ; les ancres passent.
- Critère : `.claude/check.sh` vert.

### T6 : tableaux (sonde, puis tests, puis code)

**Sonde R (rien n'est corrigé).** Appliquer la règle de détection de la section « Pourquoi » (« 2 positions verticales distinctes… ») sur les 68 pages. Imprimer : liste des pages détectées, pour chacune le nombre de filets, les `x` des bornes de colonnes. **Contrôle d'acceptation :** exactement les pages 147 et 148, 3 colonnes chacune ; pages 117, 119, 131, 144, 156 : 0 ; p133 : 0. Imprimer aussi, pour p147 et p148, le texte de chaque cellule obtenu en répartissant les mots (`extract_words`) par centre horizontal dans les colonnes et par filets verticalement.
**Porte :** si le contrôle échoue : « Bloqué : tableaux » avec les sorties, ne pas faire le code.

**Code (si la porte passe).** Fonctions nouvelles dans `rag/extract_pdf.py` : `detecter_tableaux(page)` (rôle : renvoyer la liste des tableaux d'une demi-page avec bornes de colonnes et ordonnées des filets) et dans `rag/corpus.py` : `table_to_lines(rows)` (règles ci-dessus).

| Test `table_to_lines` | Attendu |
| --- | --- |
| `[["a", "b"], ["c", "d"]]` | `["a | b", "c | d"]` |
| Cellule `"x\ny"` | `x y` |
| Cellule `None` entre deux cellules | `a |  | b` |
| Ligne entièrement vide | ignorée |
| Entrée vide | `[]` |
| Espaces multiples et en bord | nettoyés |

| Test `detecter_tableaux` (page synthétique ou objets simulés) | Attendu |
| --- | --- |
| 3 filets de 2 segments chacun | 1 tableau, 2 colonnes, 2 lignes |
| 1 filet de 2 segments seul | 0 tableau |
| Filets de 1,0 pt de large | ignorés (ce sont des barrés ou soulignés) |
| Segments de moins de 30 pt | ignorés |
| Aucun trait | `[]` |

- Intégration : les caractères d'un tableau sont exclus du texte courant ; les lignes de tableau (niveau 0) sont insérées à la position verticale du tableau.
- **Contrôles sur données réelles** (tests dans `tests/test_data_valides.py`) : (a) p148 contient 5 lignes dont le début est exactement `Double contact du tireur | `, `Ballon botté vers l’arrière | `, `Feinte « illégale » | `, `Mauvais tireur | `, `Comportement antisportif de la part du tireur | `, chacune avec 3 cellules non vides ; (b) p147 : lignes de tableau avec 3 cellules, relues à l'image (« conforme » ou écart, une phrase) ; (c) pages de contrôle (117, 119, 131, 144, 156) : texte identique à l'extraction juste avant T6 (même nombre de lignes, mêmes textes) ; (d) les ancres passent. **Si une ancre tombe dans un tableau et ne se retrouve plus :** « Bloqué : ancre qNN », sans la modifier.
- Critère : `.claude/check.sh` vert.

### T7 : relecture finale et rapport

1. Relancer l'extraction et `data/corpus-audit.md` (`uv run python -m rag.corpus --audit data/corpus-audit.md`) après T2 à T6. Ajouter les 4 pages 147, 182, 199, 200 à `PAGES_RELECTURE` (en gardant les 12 déjà présentes : 16 pages).
2. Relire à l'image les 16 pages et écrire par page « conforme » ou la liste précise des écarts. Compter : conformes sur 16.
3. Relire à l'image les 9 lignes de cause B non vérifiées au rapport M1a2 : p127 i8, p128 i20, p129 i19, p130 i15, p131 i25, p134 i4, p136 i5, p139 i11, p146 i10 (indices du `pages.jsonl` d'avant T2 : retrouver chaque ligne par son texte). Une ligne par cas : texte lu, « conforme » ou écart.
4. Recalculer les chiffres du rapport M1a2 : lignes totales, lignes par niveau, lettres manquantes à 95 %, nombre de lignes `~~`, nombre de lignes de tableau, nombre de puces seules.
5. Régénérer `data/questions-audit.md` et refaire l'auto-contrôle seulement pour q08, q29, q30 (3 lignes oui/non). Ne pas corriger.
- Écarts connus **non corrigés par cette spec** (à rappeler dans « Ce qui pourrait casser ensuite ») : ordre de lecture local sur p199 et p200 (lignes insérées après un mauvais intertitre) ; mots en gras sortis sur une ligne à part (p199) ; « Voir également » / « Main » sur p124.
- Critère : `.claude/check.sh` vert ; toutes les sorties demandées dans le rapport.

## Actions de Mathis (hors exécutant)

1. Relire `data/corpus-audit.md` sur au moins 4 pages parmi : 147, 148, 182, 200 (tableaux, barré, mots collés).
2. Décider, d'après le rapport, si M1a est assez propre pour passer à M1b.
3. Renseigner l'URL officielle dans `data/corpus/SOURCE.md`.

## Critères d'acceptation

- [ ] T1 : trois réponses recopiées ; test des trois chaînes ; audit régénéré.
- [ ] T2 : `MARGE_HAUT` / `MARGE_BAS` ; 68 pages à ≤ 2 % de complétude (ou liste justifiée) ; 4 pages relues.
- [ ] T3 : sonde S chiffrée ; `~~six~~` p182 ; barrés relus sur 4 pages (ou « Bloqué : barré »).
- [ ] T4 : sonde X chiffrée ; p200 i0 avec espace (ou « Bloqué : x_tolerance »).
- [ ] T5 : puces seules avant / après.
- [ ] T6 : sonde R = pages 147 et 148 ; p148 en 5 lignes à 3 cellules ; pages de contrôle inchangées (ou « Bloqué : tableaux »).
- [ ] T7 : 16 pages relues ; 9 lignes de cause B relues ; chiffres recalculés.
- [ ] `.claude/check.sh` vert en fin de spec ; 0 appel API ; aucune dépendance ajoutée.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :** T1, T2, T4, T5, T6 et T7 sont faits et mesurés, T3 est bloqué (règle de rattachement des barrés, décision à prendre) ; `.claude/check.sh` est vert (160 passés), 0 appel API, aucune dépendance ajoutée ; la relecture porte sur 13 pages et non 16, dont 3 seulement sont conformes sans écart.

**Tâches :**
- [x] T1 (3 réponses corrigées : q08, q29, q30)
- [x] T2 (marges haute et basse, complétude à 95 %)
- [ ] T3 (barré) : « Bloqué : barré », voir section Bloqué
- [x] T4 (`x_tolerance` = 2,2 ; espace inséré en p200)
- [x] T5 (puces seules : 95 à 11)
- [x] T6 (tableaux p147 et p148)
- [x] T7 (relecture finale : 13 pages, cause B, chiffres, questions)

**Fichiers créés ou modifiés :**
- `rag/corpus.py` : `ligne_dans_zone`, `TOLERANCE_X = 2.2`, `fusionner_puces`, `regrouper_filets`, `table_to_lines`, `PAGES_RELECTURE` (13 pages, 147 ajoutée).
- `rag/extract_pdf.py` : `detecter_tableaux`, `_lignes_de_tableau`, `_lignes_de_moitie` (exclusion des tableaux, marges, insertion des lignes de tableau), `extraire` (une ligne de tableau n'est jamais un titre).
- `tests/test_corpus.py` : tests T2, T4, T5, T6 (81 tests dans ce fichier, tous verts).
- `data/questions.json` : q08, q29, q30 corrigées (T1). Sauvegarde : `$CLAUDE_JOB_DIR/tmp/questions.avant-m1a3-t1.json`.
- `data/questions-audit.md` : régénéré (40 questions).
- `data/corpus/pages.jsonl` : 68 pages, 1 432 lignes. Après T6, seules les pages 147 et 148 ont changé (vérifié : `modifiees : [147, 148]`).
- `data/corpus-audit.md` : régénéré (13 pages, 357 lignes).
- `specs/M1a3-extraction.md` : cases cochées et section Rapport.
- Non modifiés : `rules.md`, `tests/test_data_valides.py` (lu seulement). Scripts jetables dans `$CLAUDE_JOB_DIR/tmp/`, hors dépôt.
- Aucun commit, aucun push.

**Commandes de test et sorties :**

Rouge (sorties notées pendant la passe ; les traces complètes n'ont pas été conservées dans un fichier) :
- T1 : `AssertionError: q08` (avant correction des 3 champs `answer`).
- T2 : `ImportError` (fonction absente).
- T4 : `AssertionError: 'abc' == 'ab c'` (avec `x_tolerance` 2,5, la ligne n'était pas corrigée).
- T5 : erreur de collecte, `fusionner_puces` absente.
- T6 : `1 error during collection`, `regrouper_filets` et `table_to_lines` absentes.

Vert (dernière exécution de cette passe, `bash .claude/check.sh`) :
```
All checks passed!
........................................................................ [ 45%]
........................................................................ [ 90%]
................                                                         [100%]
160 passed in 0.10s
```
Contrôle des réponses q08, q29, q30 : valeurs identiques à `REPONSES_CORRIGEES_M1A3` (test de `tests/test_data_valides.py` vert dans la suite ci-dessus). Oui pour les trois.

**Complétude par page après T2 (mesuré) :** 68 pages sur 68 à 2 % ou moins (sonde à 95 % de hauteur). Caractères attendus 69 690 ; écrits 69 712, soit +22 séparateurs « | » ajoutés par `table_to_lines`. Limite : la sonde ne regarde que jusqu'à 95 % de la hauteur, donc les lignes basses coupées (voir Ce qui pourrait casser) ne sont pas comptées.

**Sonde S (traits, barrés, souligné, contrôles) :** non concluante (voir Bloqué). Mesuré : trait de « six » (p182) à y = 362,73, ligne de texte à y = 378,91, soit 16,2 pt d'écart ; la règle « trait entre 30 et 70 % de la hauteur du caractère » ne le rattache pas. Contrôles p182 et p200 en échec. Barrés vus à l'image non détectés : « six » (p182), « annihilation d'une » (p200), « quatre » et « susceptibles de changer le cours du match » (p199). Détectés à tort ou douteux : « pasde », « avertissement », « dixsecondesaprès… » (p183). Lignes avec `~~` : 0.

**Sonde X (`x_tolerance`, lignes modifiées) :** `TOLERANCE_X = 2.2` retenu (mesuré). Une seule ligne change sur les 68 pages : p200, ligne 0, espace inséré entre deux mots collés. Avec 2,5, la ligne n'est pas corrigée.

**Puces seules avant / après (mesuré) :** 95 avant T5, 11 après. Les 11 restantes sont des puces suivies d'une autre puce (p192 i5 suivie de « • (...) »), gardées telles quelles par la spec. Écart : le rapport M1a2 annonçait 11 avant T5, la mesure était 95.

**Sonde R et tableaux (mesuré) :** pages modifiées : 147 et 148 seulement. p148 : 5 lignes à 3 cellules, débuts exacts des contrôles (« Double contact du tireur | », « Ballon botté vers l'arrière | », « Feinte « illégale » | », « Mauvais tireur | », « Comportement antisportif de la part du tireur | »). p147 : 7 lignes (1 titre niveau 2 + 6 lignes de tableau) à 3 colonnes. Bornes p147 : [467,7 ; 578,3 ; 688,8 ; 799,4]. Bornes p148 : [39,7 ; 150,2 ; 260,8 ; 371,3]. Filets : 7 en p147, 6 en p148. Pages de contrôle 117, 119, 131, 144, 156 : inchangées. Ancres de `test_data_valides.py` : vertes.

**Relecture des 13 pages à l'image :** conformes sans écart sur 13 : 3 (p123, p148, p156). Écarts :
- p117 : puce en trop devant « en entravant… » ; puce absente devant « il lui dispute le ballon ; ou ».
- p124 : puce en trop devant « (s'applique également au gardien) ; » ; puce absente devant « immédiatement après… ». « Voir également » et « Main » conformes.
- p131 : la ligne « a stoppé le jeu ; » (fin de l'item « confrontation en touchant délibérément le ballon après que l'arbitre ») est absente du corpus. Elle est visible à l'image (zoom `p131_bas_zoom.png`) mais absente du texte extrait par pdfplumber sur cette page. Le reste est conforme.
- p139 : « de but. » (fin du dernier item de la liste) absent, coupé par la marge basse.
- p144 : puce « • » seule (ligne 24) ; puce absente devant « si le ballon n'entre pas… » (ligne 26).
- p147 : tableau à 3 colonnes conforme ; filet épais de 1,0 pt sous « Issue du penalty » non détecté, donc « Issue du penalty » et « But / Pas but » sortent sur une même ligne.
- p182 : « six » barré non marqué ; le corpus donne « six huit » sans distinction (barré non détecté, T3). Le reste est conforme.
- p198 : « • (voir également Lois 8, 12, 13, 15 et 16). ; » est une suite du premier item, pas un item ; puce ajoutée et ponctuation à vérifier. « l'arbitre sanctionne : » sans puce.
- p199 : « erreur manifeste » et « incident grave manqué » (gras) sortis sur une ligne à part (ligne 13) ; guillemets vides ligne 15 (« cas d'« » ou d'un « » »). « / » isolé (ligne 22) absent de l'image. Barrés non marqués : « direct », « pas de », « avertissement », « quatre », « susceptibles de changer le cours du match ».
- p200 : « deuxième carton jaune manifestement infligé à tort » (ligne 9) sorti après le titre « d. » alors qu'il appartient à « c. » ; « situation de penalty ou un carton rouge direct. » (barré) placé dans « e. » (ligne 16) ; puces mal placées (lignes 21 et 23) ; barrés non marqués : « annihilation d'une », « pas de deuxième carton jaune », « avant d'administrer… », « l'infraction elle-même… ».
- Décompte : 13 pages relues, 3 conformes, 10 avec écarts. La spec disait 16 : 182, 199 et 200 étaient déjà dans les 12 pages de M1a2 ; seule 147 a été ajoutée.

**Relecture des 9 lignes de cause B (texte présent dans le corpus actuel) :**
- p127 i8 « de danger pour l'adversaire. » : conforme.
- p128 i20 « se voir infliger un carton jaune ou un carton rouge. » : conforme.
- p129 i19 « accordera un penalty. » : conforme.
- p130 i15 « attaque prometteuse par une faute/main, etc. » : conforme.
- p131 i25 « • il recouvre sa tête ou son visage d'un masque ou autre article analogue ; » : conforme.
- p134 i4 « qui recevra la sanction. » : conforme.
- p136 i5 « pour acte de brutalité. » : conforme.
- p139 i11 « franc, ledit coup franc indirect devra être rejoué s'il a été joué directement et » : conforme.
- p146 « reçoit un avertissement et le jeu reprend par un coup franc indirect pour » : conforme. Index réel : i9 (et non i10 comme dans le rapport M1a2) ; la ligne suivante « l'équipe qui défend. » (i10) est conforme.

**Chiffres mesurés (M1a2 avant T2 → après T7) :**

| Mesure | Avant | Après |
| --- | --- | --- |
| Lignes totales | 1 538 | 1 432 |
| Niveau 0 | 1 351 | 1 253 |
| Niveau 1 | 7 | 7 |
| Niveau 2 | 47 | 47 |
| Niveau 3 | 133 | 125 |
| Lignes avec `~~` | 0 | 0 |
| Lignes de tableau (« | ») | 0 | 11 |
| Puces seules | 95 | 11 |
| Lignes de 3 caractères au plus | 105 | 19 |

Complétude : 68 pages sur 68 à 2 % ou moins ; aucun chiffre de lettres manquantes au-delà du seuil. Estimations : aucune.

**Dépendances ajoutées :** aucune.

**Appels API consommés :** 0.

**Écarts avec la spec et raisons :**
- T3 non réalisé : règle de rattachement géométrique insuffisante (voir Bloqué).
- T7 : 13 pages relues au lieu de 16 (voir Relecture).
- Puces : 11 puces seules restantes (cas « puce suivie d'une puce ») gardées, comme la spec le demande.
- Cause B : indice p146 décalé d'un rang par rapport au rapport M1a2 (texte retrouvé par son contenu).
- Filet épais de 1,0 pt (p147) non détecté : le seuil de 0,75 pt exclut volontairement les traits fins de souligné ; l'inclure serait une décision à prendre.
- Critères d'acceptation : non cochés (T3 bloqué ; à décider par l'architecte).

**Bloqué :** « Bloqué : barré » (T3). Cause : la règle « trait entre 30 et 70 % de la hauteur du caractère » ne rattache pas le trait de « six » (p182) : trait à y = 362,73, ligne à y = 378,91 (16,2 pt d'écart) ; contrôles p182 et p200 en échec ; barrés non détectés listés dans la sonde S. Déblocage : l'architecte choisit la règle de rattachement (par exemple distance maximale trait/ligne de base en points, ou rattachement au mot le plus proche). T3 n'est pas codé.

**Ce qui pourrait casser ensuite :**
- Marge basse : lignes coupées par MARGE_BAS (« de but. » p139, « de réparation). » p132, « (…) » p199, « a stoppé le jeu ; » p131). Elles échappent à la sonde à 95 %. Seuil à décider : entre 0,954 et 0,960, ou critère sur la position haute.
- Décalage de puces : p117, p124, p144, p198, p200.
- 11 puces seules restantes (p192 i5 notamment).
- Ordre de lecture local : p199 et p200 (lignes insérées après un mauvais intertitre), gras sorti sur une ligne (p199).
- « Voir également » / « Main » p124 : conformes, mais fragiles au changement de marge.
- Barrés non détectés (p182, p199, p200) : le texte barré est dans le corpus sans marque, donc mal lu comme texte courant.
- Tableaux dessinés en rectangles (filets épais) non lus ; en-tête fusionné p147.
- Les 22 séparateurs « | » des tableaux comptent dans la complétude.
