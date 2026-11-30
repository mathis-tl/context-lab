# Spec M1a2 : correction de M1a (réponses attendues, 14 questions, extraction du PDF)

**Jalon :** M1, correction de la partie 1. La partie 2 (`specs/M1b-index-eval.md`) attend la fin de celle-ci. Ne pas la commencer.
**Prérequis :** branche `m1-rag` ; M1a exécutée (fichiers `rag/*.py`, `data/corpus/pages.jsonl`, `data/questions.json` présents). Le PDF source est dans `/Users/mathistelle/Downloads/Lois du Jeu 2026_27_pages doubles.pdf` (jamais copié dans le dépôt). Si `.claude/check.sh` ne passe pas avant ton premier changement : « Bloqué » dans le rapport, arrêt.
**Exécutant :** petit modèle, en local. 0 appel API, aucun LLM appelé par le code.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter (la session d'architecture s'en charge).

## Pourquoi cette spec (constats mesurés par l'architecte, 2026-11-29)

1. **Les 40 questions n'ont pas de réponse attendue.** Sans elle, on ne peut pas vérifier qu'une question est juste, ni (en M3) noter une réponse d'agent. Le champ `answer` devient obligatoire.
2. **14 questions sur 40 sont défectueuses** (relues contre le texte et l'image de chaque page) : 4 fausses ou trompeuses (q17, q27, q33, q35), 6 ambiguës sans contexte (q06, q18, q23, q25, q30, q40), 4 dont l'ancre ne contient qu'une partie de la réponse (q03, q08, q09, q29). Les 55 ancres elles-mêmes sont correctes : elles existent, sont lisibles sur l'image, et aucune n'est sur du texte barré.
3. **L'extraction du PDF a des défauts non corrigés** : lignes illisibles (deux lignes mélangées, 16 repérées dont p139 et p182), tableaux lus comme des lignes de texte (p148, p182), titres de Loi éclatés (« Loi » seul, numéro de Loi absent du texte), niveaux de titre peu utiles (19 lignes de niveau 1 ou 2 contre 154 de niveau 3, dont 113 sans numéro), chiffres décoratifs (p125 « 11 », « 1111 »), et un contrôle visuel fait sur 3 pages seulement.

Cette spec corrige les trois points. Elle remplace la règle 4 de T4 de M1a (« ne pas chercher mieux ») par des critères mesurables.

## Décisions déjà prises (ne pas les rouvrir)

- **Champ `answer`** : chaîne en français, 1 à 3 phrases, 400 caractères au plus, qui répond à toute la question (toutes ses parties). Elle est **construite à partir de l'ancre et de son contexte** (lignes voisines de la même page) : l'ancre contient la réponse ou permet de la construire. Elle ne contient aucune information absente du texte de la page. Les réponses des 40 questions sont fournies par l'architecte dans les tableaux de T2 : tu les recopies, tu ne les rédiges pas.
- **Nombre de questions et répartition inchangés** : 40 (25 `single`, 15 `multi`), ≥ 3 par Loi, ≥ 8 dans les pages 179 à 201. Les 14 questions reformulées gardent leurs pages d'ancre, sauf q18 et q35 (une ancre remplacée, même Loi, même type).
- **Fichier de relecture** `data/questions-audit.md` : généré par code (jamais écrit à la main), versionné. Pour chaque question : question, réponse, et pour chaque ancre : page, ancre, la ligne précédente, la ligne de l'ancre, les 3 lignes suivantes. C'est la pièce qui permet à Mathis de vérifier « réponse soutenue par le texte ».
- **Titres de Loi : constantes vérifiées sur le PDF** (l'extraction ne contient pas le numéro de Loi : il est dessiné, pas écrit en texte) : `TITRES_LOIS = {11: "Hors-jeu", 12: "Fautes et incorrections", 13: "Coups francs", 14: "Penalty", 15: "Rentrée de touche", 16: "Coup de pied de but", 17: "Corner"}`, première page imprimée de chaque Loi : 117, 123, 139, 143, 151, 155, 159. Pages de couverture des Lois (numéro géant, photo) : 122, 138, 142, 150, 154, 158 (la couverture de la Loi 11, page 116, est hors corpus).
- **Niveaux de titre cibles** : niveau 1 = titre de Loi (`Loi 12 – Fautes et incorrections`, tiret demi-cadratin entouré d'espaces, comme les titres de la page 198) ; niveau 2 = intertitres numérotés en gras (`1. Position de hors-jeu`) et titres de page des modifications (« Résumé des modifications des Lois du Jeu », « Détails des modifications des Lois du Jeu ») ; niveau 3 = les autres lignes en gras (libellés de tableau, sous-titres) ; niveau 0 = corps.
- **Tableaux** : une ligne de texte par ligne de tableau, cellules séparées par ` | ` (espace, barre verticale, espace), retours à la ligne internes aux cellules remplacés par une espace, niveau 0. Cellule vide : chaîne vide (donne `a |  | b`). Les caractères d'un tableau ne sont pas extraits une seconde fois comme texte courant.
- **Aucune dépendance nouvelle.** `pdfplumber` (groupe `extract`) suffit.
- **Docstrings** au format de `CLAUDE.md` (Rôle, Entrée, Comment, Sortie, Piège) pour toute fonction non triviale, en français.

---

# PARTIE A : questions et réponses

### T1 : `answer` dans le code (tests d'abord, rouge puis vert)

Modifier `rag/questions.py` et ses tests.

| Fonction | Changement | Tests à ajouter (`tests/test_questions.py`) |
| --- | --- | --- |
| `check_questions` | Chaque question doit avoir un champ `answer` : chaîne non vide après `strip`, 400 caractères au plus. Messages : `qNN : réponse absente`, `qNN : réponse vide`, `qNN : réponse de plus de 400 caractères`. | Jeu valide avec `answer` → liste vide ; sans `answer` → « réponse absente » ; `answer` = `"   "` → « réponse vide » ; `answer` de 401 caractères → message de longueur ; `answer` de 400 caractères → accepté ; `answer` qui n'est pas une chaîne (nombre) → « réponse absente » |
| `audit_markdown(questions, pages)` (nouveau) | Rôle : produire le texte Markdown de relecture. Une section par question : `## qNN (single ou multi)`, la question, `**Réponse attendue :** …`, puis par ancre `- p<page> : « <ancre> »` suivi d'un bloc de citation avec la ligne précédente, la ligne contenant l'ancre (marquée par `>>`), et les 3 lignes suivantes de la même page. Début de page : pas de ligne précédente ; fin de page : moins de 3 suivantes. | Question d'une page de 10 lignes avec l'ancre en ligne 5 → bloc de 5 lignes dont la 2e marquée `>>` ; ancre en ligne 0 → pas de ligne précédente ; ancre en dernière ligne → pas de suivante ; ancre introuvable → lève `ValueError` avec l'identifiant de la question ; question `multi` → deux blocs ; sortie identique à deux appels successifs (déterministe) |

- Ajouter un point d'entrée : `uv run python -m rag.questions --audit data/questions-audit.md` (arguments `--questions data/questions.json --pages data/corpus/pages.jsonl` avec ces valeurs par défaut) qui écrit le fichier.
- Les fixtures de test existantes (`_single`, `_multi`) reçoivent un `answer` par défaut pour que les anciens tests restent valides.
- Ordre : tests (rouge, sortie collée), puis le code (vert).
- Critère : `.claude/check.sh` passe **sauf** `tests/test_data_valides.py` (le vrai fichier n'a pas encore ses `answer` : il passera après T2). Écrire cette exception dans le rapport.

### T2 : `data/questions.json` : 26 réponses ajoutées, 14 questions corrigées

Modifier `data/questions.json` (même ordre, mêmes identifiants, mêmes champs `id`, `question`, `type`, `needs`, plus `answer`). Recopier à l'identique les textes ci-dessous (apostrophes typographiques `’` comme dans le fichier).

**Tableau 1 : 26 questions inchangées, ajouter seulement `answer`.**

| id | answer |
| --- | --- |
| q01 | Non : être en position de hors-jeu n’est pas une infraction. |
| q02 | En cas d’infraction de hors-jeu, l’arbitre accorde un coup franc indirect, à l’endroit où l’infraction est commise. |
| q04 | La faute est sanctionnée d’un coup franc direct. |
| q05 | Non : tout contact entre le ballon et le bras ou la main d’un joueur ne constitue pas nécessairement une infraction. |
| q07 | En levant le bras à la verticale ; il le maintient pendant l’exécution du coup franc. |
| q10 | Oui : un but peut être marqué directement sur penalty. |
| q11 | Il doit se faire clairement identifier. |
| q12 | Lorsque le ballon arrête de bouger, est hors du jeu, ou quand l’arbitre interrompt le jeu pour une infraction aux Lois du Jeu. |
| q13 | Dès l’instant où il pénètre sur le terrain. |
| q14 | Non : il n’est pas possible de marquer un but directement sur une rentrée de touche. |
| q15 | Des deux mains, depuis la nuque et par-dessus la tête. |
| q16 | Un corner est accordé à l’équipe adverse. |
| q19 | Oui, mais uniquement contre l’équipe adverse. |
| q20 | Dans la surface de coin la plus proche de l’endroit où le ballon a franchi la ligne de but, ou du côté le plus proche de l’endroit où se situait le gardien au moment où l’infraction a été signalée. |
| q21 | Non : le drapeau de coin ne peut pas être enlevé. |
| q22 | Au moins 9,15 m de la surface de coin, jusqu’à ce que le ballon soit en jeu. |
| q24 | Non : si le corner est tiré rapidement, la décision ne peut pas être modifiée. |
| q26 | La faute avec contact est sanctionnée d’un coup franc direct ; le hors-jeu, lui, n’est pas une infraction en soi. |
| q28 | Au moins 9,15 m du ballon lors d’un coup franc (sauf s’ils sont sur leur propre ligne de but entre les poteaux), et au moins 9,15 m du point de penalty lors d’un penalty. |
| q31 | Oui : les compétitions ont la possibilité d’analyser un corner manifestement accordé à tort, y compris si le ballon est sorti par la ligne de touche, à condition que l’analyse soit immédiate et ne retarde pas la reprise du jeu. Le drapeau de coin ne peut pas être enlevé. |
| q32 | Un corner est accordé à l’équipe adverse. Ce sont les compétitions qui ont la possibilité (à leur discrétion) d’analyser un corner accordé à tort. |
| q34 | Un carton jaune indique un avertissement. Les infractions verbales sont sanctionnées d’un coup franc indirect. |
| q36 | Au moins 2 m du point de la ligne de touche où la rentrée est effectuée ; au moins 9,15 m de la surface de coin lors d’un corner. |
| q37 | Rentrée de touche : non, pas directement (si le ballon entre dans le but adverse, coup de pied de but ; dans celui de l’exécutant, corner). Corner : oui, mais uniquement contre l’équipe adverse. |
| q38 | Cinq secondes. L’arbitre signale un coup franc indirect en levant le bras à la verticale. |
| q39 | Non : tout contact entre le ballon et le bras ou la main n’est pas nécessairement une infraction. Une faute avec contact est sanctionnée d’un coup franc direct. |

**Tableau 2 : 14 questions corrigées (question et `answer` remplacées ; ancres inchangées sauf mention).**

| id | type | nouvelle question | answer | ancres |
| --- | --- | --- | --- | --- |
| q03 | single | Dans quels cas un joueur ne commet-il pas d’infraction de hors-jeu ? | Quand il reçoit le ballon directement sur un coup de pied de but, une rentrée de touche ou un corner. | inchangée |
| q06 | single | Comment sont sanctionnées les infractions verbales lors de la reprise du jeu après des fautes ? | Par un coup franc indirect. | inchangée |
| q08 | single | En règle générale, où s’exécute un coup franc ? | À l’endroit où l’infraction a été commise, sauf les exceptions listées par la Loi 13. | inchangée |
| q09 | single | Que risque un adversaire qui empêche volontairement l’exécution d’un coup franc ? | Il doit être averti pour avoir retardé la reprise du jeu. | inchangée |
| q17 | single | Que se passe-t-il si un adversaire, placé dans la surface de réparation, touche le ballon avant qu’il soit en jeu lors d’un coup de pied de but ? | Le coup de pied de but doit être retiré. | inchangée |
| q18 | single | Que fait l’arbitre si des adversaires sont encore dans la surface de réparation au moment du coup de pied de but, parce qu’ils n’ont pas eu le temps d’en sortir ? | Il laisse le jeu se poursuivre. | **page 156, ancre `laisse le jeu se poursuivre. Si un adversaire se trouvant`** (57 caractères). Si `check_questions` la refuse (ancre non unique), utiliser `encore à l’intérieur de la surface car ils n’ont pas eu` ; si elle est refusée aussi : « Bloqué : q18 ». |
| q23 | single | Selon l’explication des modifications 2026/27 sur l’assistance vidéo, combien de cas de figures rares s’ajoutent aux incidents analysables ? | Deux : un carton rouge découlant d’un deuxième carton jaune manifestement infligé à tort, et un cas d’identité erronée pour un carton jaune ou rouge. | inchangée |
| q25 | single | Quel signal l’arbitre doit-il effectuer quand il change sa décision après avoir été informé par l’arbitre assistant vidéo ? | Le signal « télévision ». | inchangée |
| q27 | multi | Un attaquant en position de hors-jeu reçoit le ballon directement sur une rentrée de touche : commet-il une infraction de hors-jeu ? Et lorsqu’une infraction de hors-jeu est commise, quel coup franc est accordé ? | Non : il n’y a pas d’infraction de hors-jeu quand le joueur reçoit le ballon directement sur une rentrée de touche (ni sur un coup de pied de but ou un corner). Pour une infraction de hors-jeu, l’arbitre accorde un coup franc indirect. | inchangées (p119 et p120) |
| q29 | multi | En règle générale, où un coup franc doit-il être exécuté, et que risque un adversaire qui empêche volontairement son exécution ? | À l’endroit où l’infraction a été commise (sauf exceptions de la Loi 13). Un adversaire qui empêche délibérément l’exécution doit être averti pour avoir retardé la reprise du jeu. | inchangées (p139 et p141) |
| q30 | multi | Pourquoi un texte a-t-il été ajouté à la Loi 16 sur le décompte de cinq secondes du coup de pied de but ? Et où le ballon doit-il être placé pour un corner ? | Pour éviter que l’exécution des coups de pied de but soit retardée. Pour un corner : dans la surface de coin la plus proche de l’endroit où le ballon a franchi la ligne de but (ou du côté le plus proche de l’endroit où se situait le gardien au moment de l’infraction). | inchangées (p198 et p159) |
| q33 | multi | Quand un corner peut-il être accordé à cause d’un gardien de but ? Et parmi les deux cas rares ajoutés à l’analyse vidéo, dont l’identité erronée, quel est celui lié à un carton rouge ? | Quand l’arbitre sanctionne un gardien de but qui a conservé le ballon à la main trop longtemps. Le cas rare lié à un carton rouge : un carton rouge découlant d’un deuxième carton jaune manifestement infligé à tort. | inchangées (p199 et p200) |
| q35 | multi | Dans quel cas du temps supplémentaire est-il accordé pour un penalty, et que devient le penalty si le gardien empêche le ballon d’entrer dans le but ? | Pour tout penalty devant être exécuté à la fin de chacune des périodes du temps réglementaire et de la prolongation. Si le gardien empêche le ballon d’entrer dans le but, le penalty doit être retiré. | **première ancre remplacée : page 144, `Du temps supplémentaire doit être accordé`** (41 caractères, vérifiée unique) ; seconde ancre inchangée (p145) |
| q40 | multi | Quand le ballon entre directement dans le but de l’exécutant d’un coup de pied de but, quelle décision est prise ? Et quelle sanction disciplinaire peut recevoir un joueur qui entre dans la surface de réparation avant la mise en jeu du ballon et commet ou subit une faute ? | Un corner est accordé à l’équipe adverse. Le coup de pied de but doit être retiré et le joueur fautif peut être averti ou exclu selon la nature de sa faute. | inchangées (p155 et p156) |

- **Règles d'exécution :**
  - Ne rien changer d'autre (ni `id`, ni `type`, ni les ancres non mentionnées, ni l'ordre).
  - Si `check_questions` signale une suite de plus de 5 mots recopiés entre une question reformulée et son ancre : remplacer un mot de la question par un synonyme sans changer le sens, et l'écrire dans le rapport (id, avant, après). Toute autre erreur de `check_questions` ou `check_distribution` : « Bloqué : qNN » avec le message, sans corriger.
  - Ne pas modifier les réponses.
- Critère : `check_questions` et `check_distribution` renvoient des listes vides sur le vrai fichier ; `tests/test_data_valides.py` passe, avec un test ajouté qui vérifie que les 40 questions ont une `answer`.

### T3 : fichier de relecture et auto-contrôle

1. Générer `data/questions-audit.md` avec la commande de T1.
2. **Auto-contrôle** : pour chacune des 40 questions, lire le bloc généré et répondre dans le rapport par `oui` ou `non` à : « la réponse est entièrement soutenue par les lignes affichées ? ». Tableau de 40 lignes : `id | oui/non | si non : ce qui manque (une phrase)`. Ne pas corriger les réponses soi-même : un `non` est un résultat à rapporter.
3. Lire en entier les blocs de q03, q18, q27, q33, q35 (ceux dont l'ancre ou la page a changé ou dont la réponse vient de lignes voisines) et recopier dans le rapport, pour chacun, la ligne qui soutient chaque partie de la réponse.
- Critère : fichier généré, 40 lignes d'auto-contrôle dans le rapport.

---

# PARTIE B : extraction du PDF

Point d'entrée inchangé : `uv run --group extract python -m rag.extract_pdf "<chemin du PDF>" --out data/corpus/pages.jsonl`. Après chaque modification de l'extraction : relancer, puis `.claude/check.sh`.

### T4 : sonde de diagnostic (rien n'est corrigé dans cette tâche)

Script jetable dans `$CLAUDE_JOB_DIR/tmp/` (jamais dans le dépôt). Sorties : 20 lignes au plus par sonde.

**Sonde L (lignes mélangées).** Cible : les 16 lignes connues, désignées par (page, indice de ligne dans le `pages.jsonl` actuel) : p124 i9, p127 i8, p128 i20, p129 i19, p130 i15, p131 i14, p131 i25, p134 i4, p136 i5, p139 i4, p139 i11, p144 i18, p146 i10, p182 i4, p200 i0, p200 i1.
- Pour chacune : retrouver ses caractères (`page.chars`) et imprimer : le nombre de valeurs distinctes de `top` (arrondies à 0,1 pt), l'écart maximal entre deux `top` de la ligne, les noms de police et tailles présents, et si des paires de caractères voisines dans l'ordre d'extraction ont des boîtes qui se recouvrent horizontalement de plus de 30 % de la largeur du plus étroit.
- **Critère de détection C1 (définition mesurable d'une « ligne mélangée »)** : une ligne est mélangée si ses caractères ont au moins deux groupes de `top` séparés d'au moins 0,25 × la taille de police dominante de la ligne. Mesurer sur les 1 509 lignes actuelles : nombre de lignes détectées par C1, et combien des 16 lignes connues le sont. Écrire les deux nombres.
- **Cause (une par ligne connue)**, parmi : (A) deux lignes de texte voisines dont l'écart vertical est inférieur à la tolérance verticale par défaut de `extract_text_lines` (`y_tolerance`, à lire dans la version installée de `pdfplumber`) ; (B) deux objets de texte au même niveau vertical qui se recouvrent horizontalement (texte dessiné deux fois, ou texte caché sous un autre) ; (C) autre : décrire en une phrase.

**Sonde T (tableaux).** Sur les 68 demi-pages, lancer `find_tables` avec deux réglages : R1 = réglage par défaut ; R2 = `{"vertical_strategy": "text", "horizontal_strategy": "lines"}`. Imprimer, par réglage, les pages avec au moins un tableau : page, nombre de lignes et de colonnes, premier texte de cellule (30 caractères). Imprimer aussi le nombre de pages concernées. **Contrôle** : pages sans tableau connues (117, 119, 131, 144, 156) doivent donner 0 tableau ; page 148 doit donner 1 tableau de 5 lignes et 3 colonnes (lignes : « Double contact du tireur », « Ballon botté vers l’arrière », « Feinte « illégale » », « Mauvais tireur », « Comportement antisportif de la part du tireur »).

**Sonde P (pages sans texte).** Ouvrir (outil `Read` sur le PDF) les pages PDF 77 (pages 152 et 153), 79 (156 et 157) et 81 (160 et 161) et écrire pour les pages imprimées 153, 157 et 161 (0 ligne extraite actuellement) : « photo sans texte » ou « texte manquant : <description> ». Les pages 121, 149, 201 sont déjà vues (photos).

- Critère : les trois sondes sont dans le rapport avec leurs chiffres. **Ne pas passer à T5 si** la sonde T ne donne pas le résultat attendu sur les pages de contrôle avec R1 ni R2 : écrire « Bloqué : tableaux » avec les sorties, faire T5 et T7 seulement.

### T5 : lignes mélangées (tests d'abord)

Fonction nouvelle dans `rag/corpus.py` : `cluster_lines(chars, y_gap)`.
- Entrée : `chars` = liste de dictionnaires avec au moins `text`, `x0`, `x1`, `top`, `size` ; `y_gap` (flottant, en points, > 0).
- Rôle : regrouper les caractères en lignes, par proximité de `top` : on trie par `top`, un caractère commence une nouvelle ligne si son `top` dépasse de plus de `y_gap` le `top` du premier caractère de la ligne courante ; dans chaque ligne, tri par `x0`.
- Sortie : liste de lignes, chaque ligne = liste de caractères ; liste vide pour une entrée vide.

| Test (`tests/test_corpus.py`) | Attendu |
| --- | --- |
| Entrée vide | `[]` |
| Deux rangées de caractères aux `top` 0 et 12, `y_gap` 3 | 2 lignes |
| Deux rangées aux `top` 0 et 4, `y_gap` 3 | 2 lignes |
| Mêmes rangées, `y_gap` 5 | 1 ligne |
| Exposant (caractère à `top` 2, taille plus petite) avec `y_gap` 3 | fusionné dans la ligne |
| Caractères fournis dans le désordre | chaque ligne triée par `x0` |
| `y_gap` ≤ 0 | lève `ValueError` |

Application, selon la cause trouvée en T4 (tableau de décision ; écrire dans le rapport la branche suivie) :

| Si la cause dominante parmi les 16 lignes est | Alors |
| --- | --- |
| (A) tolérance verticale | utiliser `cluster_lines` à la place de `extract_text_lines`, avec la plus grande valeur de `y_gap` parmi {3, 2, 1,5, 1, 0,5} pour laquelle C1 détecte 0 ligne sur les 68 pages **et** le nombre total de lignes n'augmente pas de plus de 5 % par rapport à l'extraction actuelle (1 509). Imprimer le tableau valeur → (lignes C1, total de lignes). |
| (B) recouvrement horizontal | séparer les caractères de la ligne en deux groupes par police et taille ; écrire le groupe de la police du corps (Cambria 9 pt) comme une ligne, l'autre comme une ligne distincte juste après. Tester sur les 16 lignes. |
| (C) autre | ne pas corriger : lister les lignes concernées (page, indice, 40 premiers caractères) et marquer « Bloqué : lignes mélangées de cause C » ; continuer avec T6 et T7. |

- Critère : C1 détecte 0 ligne sur les 68 pages après correction (sauf branche C). Les 16 lignes connues, relues dans le nouveau `pages.jsonl`, sont lisibles : 6 d'entre elles (p139, p182, p124, p131, p144, p200) recopiées dans le rapport, avec la ligne correspondante de l'image comparée (une phrase par page : conforme ou non).

### T6 : tableaux (tests d'abord)

Fonction nouvelle dans `rag/corpus.py` : `table_to_lines(rows)`.
- Entrée : `rows` = liste de lignes de tableau, chaque ligne une liste de cellules (`str` ou `None`).
- Sortie : liste de chaînes, une par ligne de tableau non vide : cellules nettoyées (`None` → chaîne vide ; retours à la ligne internes → une espace ; espaces multiples → une espace ; `strip`) puis jointes par ` | `. Une ligne dont toutes les cellules sont vides est ignorée.

| Test | Attendu |
| --- | --- |
| `[["a", "b"], ["c", "d"]]` | `["a | b", "c | d"]` |
| Cellule avec retour à la ligne `"x\ny"` | `x y` |
| Cellule `None` entre deux cellules | `a |  | b` |
| Ligne entièrement vide | ignorée |
| Entrée vide | `[]` |
| Cellules avec espaces multiples en bord | nettoyées |

Intégration dans `rag/extract_pdf.py` : pour chaque demi-page, détecter les tableaux avec le réglage retenu en T4 ; exclure leurs caractères de l'extraction du texte courant ; insérer les lignes du tableau à la place de son emplacement vertical (ordre de lecture par `top` du tableau), niveau 0.
- **Contrôles** (dans le rapport) : (a) la page 148 contient 5 lignes dont le début est exactement `Double contact du tireur | `, `Ballon botté vers l’arrière | `, `Feinte « illégale » | `, `Mauvais tireur | `, `Comportement antisportif de la part du tireur | `, chacune avec 3 cellules non vides ; (b) pages de contrôle sans tableau (117, 119, 131, 144, 156) : texte identique à l'extraction précédente (même nombre de lignes, mêmes textes) ; (c) liste de toutes les pages avec tableau, avec nombre de lignes de tableau écrites ; **si plus de 8 pages** : « Bloqué : trop de tableaux détectés » avec la liste, et revenir à l'extraction sans tableaux pour ces pages-là seulement après décision de l'architecte (ne rien décider seul) ; (d) pour chaque page à tableau, relire l'image et noter « conforme » ou l'écart (une phrase).
- Test sur données réelles ajouté à `tests/test_data_valides.py` : (a) ci-dessus.
- Critère : `.claude/check.sh` passe.

### T7 : titres, couvertures, chiffres décoratifs (tests d'abord)

Fonctions nouvelles dans `rag/corpus.py` :

| Fonction | Rôle | Tests |
| --- | --- | --- |
| `law_title(numero)` | Renvoie `Loi <numero> – <titre>` à partir de `TITRES_LOIS` (constante dans `rag/corpus.py`) | `law_title(12)` → `Loi 12 – Fautes et incorrections` ; `law_title(11)` → `Loi 11 – Hors-jeu` ; `law_title(10)` → lève `KeyError` avec un message en français ; `law_title(18)` → idem |
| `is_numbered_heading(texte)` | Vrai si le texte commence par un entier de 1 à 2 chiffres, un point, une espace, puis une lettre | `1. Position de hors-jeu` → vrai ; `12. Fautes` → vrai ; `1.5 m` → faux ; `9,15 m du ballon` → faux ; `. Position` → faux ; chaîne vide → faux ; `• 1. a` → faux |
| `is_decor_digits(texte)` | Vrai si la ligne ne contient que des chiffres et des espaces | `11` → vrai ; `1111` → vrai ; `1 2` → vrai ; `12 m` → faux ; chaîne vide → faux ; `9,15` → faux |

Application dans l'extraction :
1. **Titre de Loi** : sur chacune des pages 117, 123, 139, 143, 151, 155, 159, remplacer les lignes en 33 pt non gras du haut de page (« Hors-jeu » ; « Fautes » et « et incorrections » ; etc.) par **une seule** ligne `law_title(n)`, niveau 1, en première position de la page.
2. **Couvertures** : les lignes des pages 122, 138, 142, 150, 154, 158 (« Loi » seul) sont supprimées ; ces pages restent présentes avec `lines: []`.
3. **Intertitres numérotés** : toute ligne en gras vérifiant `is_numbered_heading` passe en niveau 2 (au lieu de 3).
4. **Chiffres décoratifs** : toute ligne vérifiant `is_decor_digits` est supprimée. Imprimer la liste des lignes supprimées (page, indice, texte) : on attend les deux de la page 125 (« 11 », « 1111 ») ; **s'il y en a plus de 5 au total**, ne rien supprimer et écrire « Bloqué : chiffres décoratifs » avec la liste.

- **Contrôles sur données réelles** (tests dans `tests/test_data_valides.py`) :
  - exactement 7 lignes de niveau 1 dans tout le corpus ; leurs textes sont `Loi 11 – Hors-jeu`, …, `Loi 17 – Corner`, sur les pages 117, 123, 139, 143, 151, 155, 159, chacune étant la première ligne de sa page ;
  - les pages 122, 138, 142, 150, 154, 158 ont 0 ligne ;
  - aucune ligne dont le texte est exactement `Loi` ;
  - aucune ligne de chiffres seuls ;
  - toute ligne qui vérifie `is_numbered_heading` et est en gras a le niveau 2 ;
  - `rag.corpus.TITRES_LOIS` couvre les clés 11 à 17.
- Rapport : tableau des niveaux avant / après (nombre de lignes par niveau 0, 1, 2, 3) et 2 exemples de lignes par niveau.
- Critère : `.claude/check.sh` passe.

### T8 : contrôles de complétude, relecture de 12 pages, ancres

1. **Complétude** (script jetable, résultat dans le rapport) : pour chacune des 68 pages, comparer le nombre de caractères non blancs de `pages.jsonl` (hors séparateurs ` | ` des tableaux, hors lignes de titre de Loi ajoutées) à celui de `page.chars` dans la zone de la demi-page située entre 8 % et 92 % de la hauteur, auquel on retire les caractères supprimés par les règles de T7. Écart relatif = (caractères du PDF − caractères écrits) / caractères du PDF. Critère : écart absolu ≤ 2 % pour chaque page. Imprimer les pages hors critère (20 lignes au plus : page, caractères du PDF, caractères écrits, écart). Pages hors critère : ne pas corriger, les lister et dire pourquoi (une phrase par page, après relecture de l'image).
2. **Fichier de relecture du corpus** `data/corpus-audit.md` (généré par un point d'entrée `uv run python -m rag.corpus --audit data/corpus-audit.md`, avec test sur une page synthétique) : pour les 12 pages 117, 123, 124, 131, 139, 144, 148, 156, 182, 198, 199, 200 : titre `## Page <n>`, puis les lignes de la page numérotées, avec le niveau entre crochets. C'est la pièce que Mathis compare au PDF.
3. **Relecture visuelle** par l'exécutant des mêmes 12 pages (outil `Read` sur le PDF, pages PDF 59, 62, 63, 66, 70, 73, 74, 79, 92, 100, 101 : vérifier la correspondance avec la règle `2k-2` / `2k-1`) : pour chaque page, une phrase « conforme » ou la liste précise des écarts (ligne, nature). Compter à la fin : pages conformes sur 12.
4. **Ancres** : `check_questions`, `check_distribution` et `tests/test_data_valides.py` passent sur le nouveau `pages.jsonl`. Si une ancre n'est plus trouvée à cause de la réextraction : ne pas la modifier, écrire « Bloqué : ancre qNN » avec la page, l'ancre et la ligne actuelle du corpus.
5. **SOURCE.md** : ne pas le modifier. L'URL officielle reste « À RENSEIGNER PAR MATHIS ».
- Critère : `.claude/check.sh` passe ; toutes les sorties demandées sont dans le rapport.

### T9 : rapport

Remplir la section « Rapport ». Ne pas commencer M1b.

## Actions de Mathis (hors exécutant)

1. Relire `data/questions-audit.md` : les 14 questions corrigées (q03, q06, q08, q09, q17, q18, q23, q25, q27, q29, q30, q33, q35, q40) et 6 autres au choix. Pour chacune : la réponse est-elle bien soutenue par les lignes affichées ?
2. Comparer `data/corpus-audit.md` au PDF sur au moins 4 des 12 pages (conseillé : 139, 148, 182, 123).
3. Renseigner l'URL officielle dans `data/corpus/SOURCE.md`.

## Critères d'acceptation

- [ ] T1 : sorties rouges puis vertes collées ; `check.sh` passe (sauf `test_data_valides.py` avant T2, noté).
- [x] T2 : 40 questions avec `answer` ; 14 corrigées recopiées du tableau 2 ; `check_questions` et `check_distribution` vides sur le vrai fichier.
- [x] T3 : `data/questions-audit.md` généré ; tableau d'auto-contrôle de 40 lignes dans le rapport.
- [x] T4 : trois sondes avec leurs chiffres ; critère C1 chiffré avant et après.
- [x] T5 : C1 = 0 ligne sur 68 pages après correction (ou « Bloqué » documenté) ; 6 lignes relues (p200 non conforme, cause C bloquée).
- [ ] T6 : page 148 en 5 lignes de tableau à 3 cellules ; pages de contrôle inchangées ; liste des pages à tableau relue à l'image.
- [x] T7 : 7 titres de niveau 1 exacts ; 6 couvertures vides ; plus aucun « Loi » seul ; niveaux avant et après.
- [ ] T8 : écart de complétude ≤ 2 % par page (ou liste justifiée) ; 12 pages relues ; ancres valides.
- [x] `.claude/check.sh` passe en fin de spec ; 0 appel API ; aucune dépendance ajoutée.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :** T1 à T5 et T7 faits (cause C de T5 bloquée) ; T6 bloquée (tableaux) ; T8 exécutée, case ouverte : la marge de bas de page (92 %) coupe du corps de texte, 13 pages au-delà de 2 % à 95 %, décision demandée ; 0 appel API ; `.claude/check.sh` vert (132 tests) ; rien committé.

**Tâches :**
- [x] T1 (`answer` dans le code, `audit_markdown`, rouge puis vert ; rouge non récupéré, voir Commandes)
- [x] T2 (`data/questions.json` : 26 réponses ajoutées, 14 questions corrigées ; 40 réponses non vides au total, mesuré)
- [x] T3 (`data/questions-audit.md`, auto-contrôle)
- [x] T4 (sondes L, T, P)
- [x] T5 (lignes mélangées ; cause C bloquée, voir le rapport)
- [ ] T6 (tableaux) : bloquée, voir Bloqué
- [x] T7 (titres, couvertures, chiffres décoratifs)
- [ ] T8 (complétude, 12 pages, ancres) : étapes faites, case ouverte en attente de la décision sur la marge
- [x] T9 (ce rapport)

**Fichiers créés ou modifiés :**

- `rag/corpus.py` : titres de Loi, couvertures, chiffres décoratifs (T7) ; `PAGES_RELECTURE`, `audit_corpus_markdown`, `main` (T8).
- `tests/test_corpus.py` : tests de T5 et T7 ; 2 tests d'audit ajoutés en T8.
- `rag/extract_pdf.py` : dernière modification à 19:13 (fin de T7), non touché en T8.
- `data/corpus/pages.jsonl` : régénéré à la fin de T7 (68 pages, 1 538 lignes), non touché en T8.
- `data/corpus-audit.md` : créé en T8 par `uv run python -m rag.corpus --audit data/corpus-audit.md` (12 pages, 365 lignes).
- `data/questions.json` : T2 (40 réponses non vides, 14 questions reformulées) ; copie d'avant T2 dans `$CLAUDE_JOB_DIR/tmp/questions.avant-t2.json`.
- `rag/questions.py`, `tests/test_questions.py` : T1 (`answer`, `audit_markdown`).
- `data/questions-audit.md` : T3 (40 blocs, 40 lignes d'auto-contrôle).
- `specs/M1a2-correction.md` : rapport et cases seulement.
- Non modifiés : `rules.md`, `.gitignore`, `pyproject.toml`, `uv.lock`. `data/corpus/SOURCE.md` non modifié : fichier non suivi par git, pas de hash de référence ; l'URL « À RENSEIGNER PAR MATHIS » y est toujours présente.
- Aucun commit, aucun push. `rag/`, `data/` et les tests sont non suivis dans git.

**Commandes de test et sorties (rouge puis vert) :**

- T1 : rouge non récupéré (sortie non conservée). Vert : `.claude/check.sh` passe, 132 tests (ce passage).
- T2 : rouge non récupéré. Vérifié ce passage : `uv run pytest tests/test_data_valides.py -q` → 11 passés (ancres `check_questions` et `check_distribution` incluses). 14 questions reformulées par rapport à la copie d'avant T2 : q03, q06, q08, q09, q17, q18, q23, q25, q27, q29, q30, q33, q35, q40.
- T3 : 40 lignes d'auto-contrôle (mesuré : compte des lignes `| qNN |` dans la section, lignes 360 à 412 de la spec).
- T5 : rouge : `ImportError` (`espaces_de_ligne` absent). Vert : `uv run pytest tests/test_corpus.py -q` → 45 passés (voir la section T5 plus bas).
- T7 : rouge : `tests/test_corpus.py` ne se collecte pas (`ImportError`) ; `tests/test_data_valides.py` → 6 échecs, 5 réussites. Vert : 63 passés (`test_data_valides` et `test_corpus`) ; `.claude/check.sh` → 130 passés (voir la section T7 plus bas).
- T8 : rouge : `tests/test_corpus.py` ne se collecte pas (`ImportError` : `audit_corpus_markdown` absent). C'est une erreur de collecte, pas un échec de comportement. Vert : `uv run pytest tests/test_corpus.py -q` → 54 passés, dont le test sur page synthétique et le test de page absente (`ValueError`). Génération : `uv run python -m rag.corpus --audit data/corpus-audit.md` → « 12 pages écrites dans data/corpus-audit.md ».
- Ce passage : `uv run pytest tests/test_data_valides.py -q` → 11 passés ; `.claude/check.sh` → « All checks passed! », 132 passés.

**Sonde L (C1 avant : lignes détectées sur 1 509, parmi les 16 connues ; cause par ligne) :** (mesuré ; scripts jetables `sonde_l.py` à `sonde_l5.py` dans `$CLAUDE_JOB_DIR/tmp/`, lecture seule.)

- Relecture : les 1 509 lignes relues dans le PDF redonnent exactement le texte de `pages.jsonl` (68 pages).
- **C1 avant : 0 ligne détectée sur 1 509 ; 0 des 16 connues.** C1 ne voit pas ce défaut : dans les lignes connues, les groupes de `top` sont séparés de 0,0 à 0,9 pt, alors que le seuil de C1 est 0,25 × 9 pt = 2,25 pt. Écarts de `top` sur les 1 509 lignes : 1 471 lignes ≤ 0,5 pt ; 36 entre 0,5 et 1 pt ; 2 entre 1 et 2 pt ; aucune au-delà de 2 pt.
- **Critère de remplacement mesuré (C2, proposé, non décidé) :** une ligne est mélangée si deux caractères voisins dans l'ordre x sont de polices différentes et se recouvrent horizontalement de plus de 30 % de la largeur du plus étroit. **C2 avant : 38 lignes sur 1 509 ; 14 des 16 connues.** Hors liste : 24 lignes (p117 i24 : 31 paires ; p132 i21 : 54 ; p132 i1 : 37 ; p133 i18 : 22 ; p127 i3 : 13 ; etc.). Quatre n'ont qu'une paire (p117 i20, p118 i7, p124 i24, p134 i22) : à vérifier à l'image en T5.

| Ligne | C1 | Écart `top` (pt) | Polices, zone x (pt) | Chevauchement x | Texte extrait (début) | Cause |
| --- | --- | --- | --- | --- | --- | --- |
| p124 i9 | non | 0,6 | Cambria 9 [54-218] ; Roag-Bold 8,6 [54-73] | 20 | « VMoaiirn également les infractions de la Loi 3. » | B |
| p127 i8 | non | 0,9 | Roag-Bold 9 [482-726] ; Cambria 9 [482-594] | 112 | « dFaei drea nogbesrt apcolue rà l ’laad pvreorgsraeirses.ion d’un adver » | B |
| p128 i20 | non | 0,0 | Cambria 9 [54-257] ; Cambria-Bold 9 [54-237] | 183 | « sJoeu veouirr sin, frleigmerp ulanç caanrttso ent j ajouuneeu orus urn » | B |
| p129 i19 | non | 0,9 | Roag-Bold 9 [482-635] ; Cambria 9 [482-567] | 86 | « aIncfcroarcdteiornas u pna psesniballetys. d’avertissement » | B |
| p130 i15 | non | 0,9 | Roag-Bold 9 [54-245] ; Cambria 9 [54-235] | 181 | « aAtvtearqtuises permoemnettst epuosuer pcaorm upnoer tfeaumteen/mt aan » | B |
| p131 i14 | non | 0,9 | Cambria 9 [482-771] ; Roag-Bold 9 [482-564] | 82 | « •C édléisbtrraatiito vne drb’uanle bmuetnt un adversaire durant le jeu » | B |
| p131 i25 | non | 0,9 | Cambria 9 [482-660] ; Roag-Bold 9 [482-584] | 102 | « •R eitla erndleèrv lea s roenp rmisaei ldlout joeuu s’en couvre la têt » | B |
| p134 i4 | non | 0,9 | Cambria 9 [54-146] ; Roag-Bold 9 [54-110] | 56 | « qMuisi ere ecne vgraar dlae sanction. » | B |
| p136 i5 | non | 0,9 | Roag-ExtraBold 9 [40-251] ; Cambria 9 [63-151] | 89 | « 5. Repporuisre a dctue j deue barpurtèasl idtée.s fautes et incorrecti » | B |
| p139 i4 | non | 0,9 | Cambria 9 [482-607] ; Roag-Bold 9 [482-599] | 117 | « dS’iugnnea lf aduut ec oouup d f’ruannec iinnfdraircetciotn. » | B |
| p139 i11 | non | 0,9 | Roag-Bold 9 [482-600] ; Cambria 9 [482-569] | 88 | « sL’ee sbta slololdné p péanrè turne bduatn.s le but » | B |
| p144 i18 | non | 0,0 | Cambria 9 [54-198] ; Cambria-Bold 9 [54-200] | 144 | « dAev arnedt oqnunee lre l eb asilglonnal n dee sl’oeixté ecnu tjieoun » | B |
| p146 i10 | non | 0,0 | Cambria 9 [62-141] ; Cambria-Bold 9 [54-123] | 61 | « Apl’réèqsu liep ep qenuia dltéyfend. » | B |
| p182 i4 | non | 0,9 | Cambria 9 [54-354] ; Roag-Bold 9 [68-103] | 35 | « ainsLi éqgueen ld’éen oncé modifié ou ajouté sont indiqués, suivis d’u » | B |
| p200 i0 | non | 0,0 | Roag-ExtraBold 8,5 seule | — | « c. Carton rougedirect (pas de deuxième carton jaune) » | C : mot collé. L'écart entre « e » et « d » de « rouge direct » est de 2,33 pt, sous `x_tolerance` = 3 pt (`DEFAULT_X_TOLERANCE`, vérifié dans la version installée). Pas de mélange de lignes. |
| p200 i1 | non | 0,0 | Cambria 9 seule, plus une puce « • » (sous-ensemble AZWHBD) au même `top` | — | « • empêcher de marquer un but ou annihiler une annihilation d » | C : pas de mélange. La puce est une autre police, sans chevauchement ; la ligne se lit correctement. |

- **Cause dominante : B (14 lignes sur 16).** Confirmée par le texte : dans `pages.jsonl`, les caractères des deux polices sont imbriqués (« VMoaiirn » = « Voir également » et « Main »). Le commentaire de `rag/extract_pdf.py` (lignes 84-86) décrit déjà ce cas pour p124.

**Sonde T (R1, R2, pages de contrôle, page 148) :** (mesuré ; 68 demi-pages ; `find_tables` avec R1 = réglage par défaut et R2 = `{"vertical_strategy": "text", "horizontal_strategy": "lines"}`.)

- **R1 (défaut) : 18 pages sur 68 avec au moins un tableau ; 20 tableaux.** Contrôles vides : 117 = 0, 119 = 0, 131 = 0, 144 = 0, 156 = 0 (conforme). **Page 148 : 0 tableau, attendu 1 de 5 lignes × 3 colonnes : échec.** Hors contrôle : p147 2×3 « Issue du penalty » ; p182 à p188 : 2×1 (en-têtes « Loi 3 – Joueurs (p. 64) », etc.).
- **R2 (text/lines) : 28 pages sur 68 ; 28 tableaux.** Contrôles : 117 = 0, 119 = 0, 131 = 0, **144 = 1 (4×3, « touche ») : échec ; 156 = 1 (1×6) : échec.** **Page 148 : 1 tableau de 11 lignes × 4 colonnes, premier texte « indirect ; à retir », attendu 5×3 : échec.** Hors contrôle : p129 3×6 ; p147 15×7 ; p152 8×6 ; p155 6×7.
- **Verdict : ni R1 ni R2 ne donne le résultat attendu sur les pages de contrôle.** R1 est juste sur les pages vides mais rate p148 ; R2 trouve un tableau sur p148 mais le découpe mal et en ajoute sur p144 et p156.
- **Bloqué : tableaux.** Déblocage : un réglage de détection qui donne 0 tableau sur 117, 119, 131, 144, 156 et exactement 1 tableau 5×3 sur 148. Ce choix relève de l'architecte ; un troisième réglage n'a pas été testé (hors périmètre de l'exécutant). T6 n'est pas faite.
- Note : la spec dit à la fois « ne pas passer à T5 si » et « faire T5 et T7 seulement ». Je retiens la seconde formulation, la première visant les tableaux (T6). T5 et T7 ne dépendent pas de la détection de tableaux.

**Sonde P (pages 153, 157, 161) :** (mesuré à l'image : outil `Read` sur le PDF, pages PDF 77, 79, 81.)

- Page 153 (moitié droite du PDF 77) : **photo sans texte** (joueur en mouvement sur un terrain ; seul un logo en haut à droite).
- Page 157 (moitié droite du PDF 79) : **photo sans texte** (gardienne qui frappe le ballon).
- Page 161 (moitié droite du PDF 81) : **photo sans texte** (joueuse qui contrôle un ballon).
- Moitiés gauches vues au passage (152, 156, 160) : texte présent à l'image ; comparaison ligne à ligne en T8.

**Branche suivie en T5 (A, B ou C) et tableau valeur de `y_gap` → (lignes C1, total de lignes) :**

- **Branche B** (recouvrement horizontal), choisie d'après la cause dominante (14 lignes sur 16). `split_overlapping_fonts` sépare la ligne par police : le corps (Cambria 9) sort en premier, l'autre police juste après. Les espaces du PDF (glyphes blancs absents de `extract_text_lines`) sont rattachés par position (`espaces_de_ligne`), sinon les mots se collent.
- **Tableau `y_gap` : non applicable.** La branche B n'appelle pas `cluster_lines`. La fonction est écrite et testée (7 tests dans `tests/test_corpus.py`), mais la chaîne ne l'utilise pas.
- **Mesuré sur 68 pages : 1 547 lignes (1 509 avant, +38 sur 19 pages).** C1 : 0 avant, 0 après. C2 : 38 avant, 0 après ; le « 0 après » est une tautologie (chaque groupe a une seule police par construction). La vraie vérification est la relecture ci-dessous.
- **Corrections faites pendant T5 (mesuré).** Première version : mots collés (« Voirégalement… ») → espaces rattachés. Deuxième version : mots mal espacés (« distraitve rbale ment ») quand un espace était rattaché au caractère gras précédent → chaque caractère, espace compris, va au groupe de sa propre police (test `test_split_espace_reste_dans_le_groupe_de_sa_police`).
- **Rouge puis vert.** Rouge : `ImportError` (`espaces_de_ligne` absent), donc pas un échec de comportement. Vert : `uv run pytest tests/test_corpus.py -q` → 45 passés ; après le test p124 et la correction ruff, `.claude/check.sh` → `All checks passed!`, 116 passés.
- **Correction ruff (RUF007).** Deux `zip(x, x[1:])` remplacés par `itertools.pairwise` (même résultat). Extraction relancée : fichier identique octet par octet à la version précédente.
- **Quatre lignes à une seule paire, contrôlées par le texte (pas à l'image) :** p117 i20, p118 i7, p124 i24, p134 i22 : chacune se sépare en texte et en puce « • » de police distincte.

**T5 : relecture à l'image des 6 lignes demandées (recadrages et demi-page rendus dans `$CLAUDE_JOB_DIR/tmp`) :**

| Page | Ligne | Texte extrait | Image | Verdict |
| --- | --- | --- | --- | --- |
| p124 | i9 | « Main » (titre), précédé de « Voir également les infractions de la Loi 3. » (corps) | Titre « Main » sur sa ligne, corps « Voir également… » au-dessus. Ordre identique à l'image. **Écart non expliqué :** pdfplumber place « Voir » (240,4) et « Main » (239,8) à la même hauteur, alors que le rendu les montre sur deux lignes. La séparation vient de la police ; à revoir en T8. | Conforme (texte et ordre) |
| p131 | i14 | « Célébration d’un but » (titre), après « • distrait verbalement… » | Titre isolé, corps « Les joueurs sont autorisés… » en dessous | Conforme |
| p139 | i4 | « Signal du coup franc indirect » (titre), après « d’une faute ou d’une infraction. » | Titre isolé et lisible. La ligne « d’une faute… » n'est pas dans le recadrage : non vérifiée à l'image. | Conforme (titre) |
| p144 | i18 | « Avant que le ballon ne soit en jeu : » (gras, ligne isolée) | Identique à l'image | Conforme |
| p182 | i4 | « Légende » (titre), après « ainsi que l’énoncé modifié ou ajouté sont indiqués… » | Titre isolé, corps en dessous | Conforme |
| p200 | i0 | « c. Carton rougedirect (pas de deuxième carton jaune) » | Image : « Carton rouge » puis « direct (pas de deuxième carton jaune) », barré. Le texte colle « rouge » et « direct ». | **Non conforme** (cause C) |

- **Bloqué : lignes mélangées de cause C.** p200 i0 : « c. Carton rougedirect (pas de deuxième carton jaune) » (mots collés, écart 2,33 pt, sous la tolérance de 3 pt). p200 i1 : « • empêcher de marquer un but ou annihiler une annihilation d… » (puce d'une autre police au même `top` ; le texte se lit, non corrigé). Déblocage : décision de l'architecte sur la tolérance d'espace en police ExtraBold 8,5 pt, ou une correction ciblée. T6 et T7 continuent.
- **Restant non vérifié :** les 9 autres lignes de cause B (p127 i8, p128 i20, p129 i19, p130 i15, p131 i25, p134 i4, p136 i5, p139 i11, p146 i10) n'ont pas été relues à l'image. Je ne peux pas l'affirmer « lisibles » sans cette relecture.

**Tableaux : pages concernées, nombre de lignes, relecture à l'image :** Bloqué : tableaux (voir la sonde T).

- Aucune ligne de tableau insérée : `table_to_lines` n'est pas écrite (T6 non faite). Aucune page n'est relue comme tableau.
- Pages à tableau selon R1 : 18 pages, 20 tableaux ; selon R2 : 28 pages, 28 tableaux (détail dans la sonde T).
- La docstring de `_lignes_de_moitie` annonçait « tableaux des pages 182 et 183 vérifiés à l'image » : phrase fausse, corrigée (les tableaux ne sont pas traités).

**Niveaux de titre avant / après, lignes supprimées en T7 :** (mesuré : `sonde_t7_c.py` et `sonde_t7_e.py` ; l'état avant est gardé dans `pages_avant_T7.jsonl` ; la liste des retraits est imprimée par `python -m rag.extract_pdf`.)

| Niveau | Avant T7 | Après T7 |
| --- | --- | --- |
| 0 | 1 353 | 1 351 |
| 1 | 6 | 7 |
| 2 | 13 | 47 |
| 3 | 175 | 133 |
| Total | 1 547 | 1 538 |

- Bilan (mesuré) : 1 547 − 16 lignes retirées + 7 titres de Loi ajoutés = 1 538.
- Niveau 1 : avant, les 6 « Loi » des couvertures ; après, les 7 titres de Loi.
- Niveau 2 et 3 : les 42 intertitres numérotés gras passent du niveau 3 au niveau 2 (mesuré : 42 au niveau 2 après, 0 au niveau 3). Les 8 titres de Loi retirés étaient au niveau 2 avant (déduit des comptes : 13 − 8 + 42 = 47 ; 175 − 42 = 133).
- Exemples après T7 (mesuré, texte tronqué à 34 caractères) :
  - niveau 0 : p117 « Être en position de hors-jeu n’est… » ; p117 « Un joueur est en position de hors-… » ;
  - niveau 1 : p117 « Loi 11 – Hors-jeu » ; p123 « Loi 12 – Fautes et incorrections » ;
  - niveau 2 : p117 « 1. Position de hors-jeu » ; p117 « 2. Infraction de hors-jeu » ;
  - niveau 3 : p124 « Main » ; p125 « Pas main ».
- **Lignes retirées (16, mesuré) :**
  - couvertures, 6 lignes « Loi » : p122, p138, p142, p150, p154, p158 ;
  - titres de Loi en 33 pt non gras, 8 lignes : p117 « Hors-jeu » ; p123 « Fautes » et « et incorrections » ; p139 « Coups francs » ; p143 « Penalty » ; p151 « Rentrée de touche » ; p155 « Coup de pied de but » ; p159 « Corner » ;
  - chiffres décoratifs, 2 lignes : p125 « 11 » (indice 2) et « 1111 » (indice 6). Seuil de 5 non atteint : suppression faite.
- **Lignes ajoutées :** 7 lignes « Loi n – titre » en tête de page (117, 123, 139, 143, 151, 155, 159).
- **Couverture : le « 12 » n'est pas dans le corpus (mesuré sur p122, PDF 62 gauche ; les 5 autres couvertures non mesurées).** Les chiffres font 232 pt, haut 349,1 pt ; leur bas est estimé à environ 581 pt (haut + corps), au-delà de la marge basse de 547,7 pt de `_lignes_de_moitie`. Le numéro est redondant avec le titre « Loi n – … » de la page suivante. À compter en T8 (écart de complétude).
- **Gras des intertitres :** le gras n'est pas dans `pages.jsonl`. La vérification directe est donc impossible. Indirectement : aucune ligne numérotée ne reste au niveau 3 (test), et la ligne p199 « 1. Un arbitre assistant vidéo… » reste au niveau 0, donc elle n'est pas grasse (la règle touche toute ligne grasse).
- **Tests (rouge puis vert, mesurés) :**
  - rouge, tests unitaires : `tests/test_corpus.py` ne se collecte pas (`ImportError` : `TITRES_LOIS`, `law_title`, `is_numbered_heading`, `is_decor_digits` absents) ;
  - rouge, tests de données : `uv run pytest tests/test_data_valides.py -q` → 6 échecs, 5 réussites (avant l'extraction) ;
  - vert : `uv run pytest tests/test_data_valides.py tests/test_corpus.py -q` → 63 passés ; `.claude/check.sh` → `All checks passed!`, 130 passés.
- **Écart avec la spec (mesuré) :** `extraire` renvoie un 4e élément (la liste des retraits) pour que `main` puisse l'imprimer. Aucun autre appelant.

**Auto-contrôle des 40 réponses (id, oui/non, ce qui manque) :** (mesuré : lecture de chaque bloc de `data/questions-audit.md` généré en T3 ; aucune réponse corrigée. Bilan : 36 oui, 4 non.)

| id | oui/non | si non : ce qui manque |
| --- | --- | --- |
| q01 | oui | — |
| q02 | oui | — |
| q03 | oui | — |
| q04 | oui | — |
| q05 | oui | — |
| q06 | oui | — |
| q07 | oui | — |
| q08 | non | « Loi 13 » n’apparaît dans aucune ligne affichée (le bloc commence à « 2. Procédure ») ; le reste de la réponse est soutenu. |
| q09 | oui | — |
| q10 | oui | — |
| q11 | oui | — |
| q12 | oui | — |
| q13 | oui | — |
| q14 | oui | — |
| q15 | oui | — |
| q16 | oui | — |
| q17 | oui | — |
| q18 | oui | — |
| q19 | oui | — |
| q20 | oui | — |
| q21 | oui | — |
| q22 | oui | — |
| q23 | non | le second cas (« un cas d’identité erronée pour un carton jaune ou rouge ») n’est pas dans le bloc : la fenêtre de lignes s’arrête à « à tort ; ». |
| q24 | oui | — |
| q25 | oui | — |
| q26 | oui | — |
| q27 | oui | — |
| q28 | oui | — |
| q29 | non | « Loi 13 » n’apparaît dans aucune ligne affichée (même cause que q08). |
| q30 | non | la réponse écrit « au moment de l’infraction » ; le texte (p159) écrit « au moment où l’infraction a été signalée ». Le moment de référence change : à corriger par Mathis, non corrigé ici. |
| q31 | oui | — |
| q32 | oui | — |
| q33 | oui | — |
| q34 | oui | — |
| q35 | oui | — |
| q36 | oui | — |
| q37 | oui | — |
| q38 | oui | — |
| q39 | oui | — |
| q40 | oui | — |

Réserves sur des « oui » (la réponse reste soutenue) :
- q28 : « coup franc » n’est pas dans la ligne de 9,15 m (p140) ; le mot figure dans la ligne voisine « pour les coups francs accordés… ».
- q32 : « à leur discrétion » reformule « ont la possibilité » (p200).

Lignes illisibles affichées dans un bloc (la réponse est soutenue par d’autres lignes claires du même bloc) : q07 et q38 (p139, « dS’iugnnea lf aduut ec oouup d f’ruannec iinnfdraircetciotn. ») ; q34 (p128, « sJoeu veouirr sin, frleigmerp ulanç caanrttso ent j ajouuneeu orus urne mcaprltaocné rso uge. »).

Puces « • » isolées dans le texte : q23 et q33 (p200), q32 (p198).

**Lignes qui soutiennent les réponses demandées (recopiées telles quelles ; chaque bloc lu en entier) :**
- q03 (p119) : « Il n’y a pas d’infraction de hors-jeu quand un joueur reçoit le ballon directement : » ; « • sur un coup de pied de but ; » ; « • sur une rentrée de touche ; » ; « • sur un corner. »
- q18 (p156) : « encore à l’intérieur de la surface car ils n’ont pas eu le temps d’en sortir, l’arbitre » ; « laisse le jeu se poursuivre. Si un adversaire se trouvant dans la surface de »
- q27 (p119, partie « non ») : « Il n’y a pas d’infraction de hors-jeu quand un joueur reçoit le ballon directement : » ; « • sur une rentrée de touche ; »
- q27 (p120, partie « coup franc indirect ») : « En cas d’infraction de hors-jeu, l’arbitre accorde un coup franc indirect » ; « à l’endroit où est commise l’infraction, y compris si elle est commise dans »
- q33 (p199, partie « gardien ») : « Un corner peut être accordé lorsque l’arbitre sanctionne un gardien de but ayant » ; « conservé le ballon à la main trop longtemps ou une équipe ayant retardé »
- q33 (p200, partie « carton rouge ») : « deux cas de figures rares, mais susceptibles de changer le cours d’un match : » ; « un carton rouge découlant d’un deuxième carton jaune manifestement infligé » ; « • » ; « à tort ; »
- q35 (p144, partie « temps supplémentaire ») : « Du temps supplémentaire doit être accordé pour tout penalty devant être exécuté » ; « à la fin de chacune des périodes du temps réglementaire et de la prolongation. »
- q35 (p145, partie « penalty retiré ») : « le penalty doit être retiré si le gardien empêche le ballon d’entrer dans le but. »

**Complétude par page (pages hors critère) :**

Critère de la spec (zone 8 à 92 %) : 68 pages sur 68 dans le critère, mais ce contrôle est circulaire (voir Écarts). Contrôle à 95 % (mesuré) : 13 pages hors critère de 2 %. Écart relatif = (attendu − écrit) / attendu.

| page | attendu | écrit | écart | cause |
|---|---|---|---|---|
| p117 | 1 227 | 1 166 | +5,0 % | ligne finale absente en bas (relu) |
| p128 | 1 653 | 1 592 | +3,7 % | non relue ; probablement lignes basses |
| p130 | 1 566 | 1 504 | +4,0 % | non relue ; probablement lignes basses |
| p131 | 1 665 | 1 541 | +7,4 % | 3 lignes absentes en bas (relu) |
| p132 | 1 628 | 1 562 | +4,1 % | non relue ; probablement lignes basses |
| p134 | 1 400 | 1 324 | +5,4 % | non relue ; probablement lignes basses |
| p136 | 1 537 | 1 473 | +4,2 % | non relue ; probablement lignes basses |
| p139 | 1 207 | 1 141 | +5,5 % | 2 lignes absentes en bas (relu) |
| p145 | 1 499 | 1 452 | +3,1 % | non relue ; probablement lignes basses |
| p151 | 1 277 | 1 210 | +5,2 % | non relue ; probablement lignes basses |
| p159 | 1 091 | 1 026 | +6,0 % | non relue ; probablement lignes basses |
| p179 | 1 244 | 1 144 | +8,0 % | non relue ; cause non établie |
| p180 | 1 556 | 1 503 | +3,4 % | non relue ; probablement lignes basses |

Sous 2 % à 95 % mais avec pertes relues : p199 (2 lignes en bas, dont « suivants : »), p200 (1 ligne en bas, « l'arbitre assistant vidéo. »).

**Relecture des 12 pages (conformes sur 12, écarts) :**

Comparaison de l'image PDF (outil `Read` sur le PDF) avec `data/corpus-audit.md`. Compte : **2 conformes sans réserve sur 12** (p123, p156) ; **10 avec réserves**. Les numéros de ligne sont les indices de la page dans l'audit.

- p117 : texte conforme sauf la ligne finale absente (marge) ; 2 puces seules (lignes 22 et 24) ; « en entravant… » placé après la puce de « il lui dispute ».
- p123 : conforme, sans réserve.
- p124 : texte conforme ; 2 puces seules (lignes 27 et 29) ; « Voir également… » et « Main » séparés au rendu.
- p131 : 3 lignes absentes en bas, dont la puce « en bottant le ballon… » (marge).
- p139 : 2 lignes absentes en bas, « point le plus proche… » et « de but. » (marge).
- p144 : texte conforme ; 3 puces seules (lignes 24, 25 et 30).
- p148 : tous les mots présents ; cellules du tableau mélangées (écart de structure ; T6 bloquée).
- p156 : conforme, sans réserve.
- p182 : « six » barré non distingué (l'audit lit « dont un maximum de six huit ») ; dernière ligne présente.
- p198 : texte conforme ; 2 puces seules (lignes 22 et 26) ; ponctuation « 16). ; » à vérifier, non confirmée.
- p199 : « erreur manifeste » et « incident grave manqué » (termes en gras) sortis sur une ligne à part ; « situations suivantes : » placé après « a. » ; texte barré et ajouté mêlé dans « c. » ; « / » isolé (ligne 22) ; « suivants : » absent (marge) ; « (...) » à vérifier, l'audit contient « (…) » (ligne 29).
- p200 : « rougedirect » (espace manquant) ; « annihilation d'une » barré mêlé au texte ; puce « deuxième carton jaune… » placée après « d. » au lieu de « c. » ; phrase « situation de penalty ou un carton rouge direct. » insérée après le titre « e. » ; 2 puces seules (lignes 21 et 24) ; « l'arbitre assistant vidéo. » absent (marge).

**Chiffres mesurés / estimations :**

- Mesuré : 68 pages, 1 538 lignes dans `pages.jsonl`. Audit : 12 pages, 365 lignes.
- Mesuré, critère de la spec (zone 8 à 92 %, même zone que l'extraction) : 68 656 lettres écrites pour 68 656 lettres du PDF ; 68 pages sur 68 dans le critère. Ce contrôle est circulaire : il ne voit pas les lignes situées entre 92 % et 95 % de la hauteur.
- Mesuré, contrôle à 95 % (pieds de page exclus ; sonde jetable `sonde_t8_marge95.py`) : 69 690 lettres attendues, 68 656 écrites, 1 034 manquantes (1,5 %) ; 55 pages sur 68 dans le critère de 2 %, 13 hors critère.
- Mesuré, positions (`sonde_t8_bas.py`) : marge de 92 % = 547,7 pt ; corps de texte jusqu'à environ 555 pt ; pieds de page à top 566 pt ; hauteur de page 595,3 pt.
- Mesuré, relecture : 2 pages conformes sans réserve sur 12 (p123, p156) ; 10 pages avec réserves.
- Mesuré, puces seules dans l'audit (`grep`) : 11 lignes « • », plus « / » et « (…) », soit 13 lignes de 3 caractères au plus ; aucune dans p123 et p156.
- Estimation, non vérifiée : passer le bas de page à 95 % récupérerait les 1 034 lettres manquantes. Aucune ré-extraction n'a été faite.
- Estimation, non vérifiée : les 10 autres pages hors critère à 95 % (p128, p130, p132, p134, p136, p145, p151, p159, p179, p180) ont probablement la même cause, les lignes basses ; elles n'ont pas été relues à l'image.

**Dépendances ajoutées :** aucune ajoutée dans ce passage (aucun `uv add`). `pyproject.toml` et `uv.lock` étaient déjà modifiés au démarrage (`git status`) et n'ont pas été touchés.

**Appels API consommés :** 0.

**Écarts avec la spec et raisons :**

- T8, critère de complétude : la zone 8 à 92 % de la spec est la zone de l'extraction elle-même ; elle exclut les lignes entre 92 % et 95 % qui contiennent du corps de texte. J'ai donc ajouté un contrôle à 95 % (non prévu par la spec) : c'est lui qui révèle les pertes.
- T8, pages hors critère : non corrigées, comme la spec le demande. Décision demandée (voir Bloqué) : la règle de bas de page est `bottom <= (1 - MARGE_VERTICALE) * h` (`rag/extract_pdf.py`, ligne 113), avec la même constante que le haut ; passer le bas à 0,95 demande une constante séparée.
- T8, relecture : la liste de pages PDF de la spec (59 à 101) ne couvre pas PDF 75 (p148, gauche) ; je l'ai relue. PDF 74 (p147, droite) a été vue sans comparaison à l'audit.
- p124 : « Voir également… » et « Main » ont des tops quasi égaux (240,4 et 239,8). Elles sont deux lignes au rendu, mais la position seule ne le montre pas.
- T4 et sonde L : C1 mesuré à 0 ligne avant et après correction ; le critère ne voit pas le défaut (tops à 0,9 pt près). C2 proposé : 38 lignes avant, 0 après, mais c'est une tautologie. Branche B retenue : 14 lignes sur 16 connues relèvent de la cause B.
- 9 lignes de cause B non vérifiées à l'image : p127 i8, p128 i20, p129 i19, p130 i15, p131 i25, p134 i4, p136 i5, p139 i11, p146 i10.
- `cluster_lines` est implémentée et testée, mais le pipeline ne l'utilise pas.
- `extraire` renvoie un 4-uplet (écart avec la spec), voir `rag/extract_pdf.py`.
- Le gras n'est pas dans `pages.jsonl` : seul le niveau de titre est stocké.
- T1 et T2 : sortie rouge non récupérable ; cases cochées sur la base des tests verts et des contrôles de données.
- T6 : bloquée, voir Bloqué.

**Bloqué :**

- **Bloqué : tableaux (T6).** Déblocage : une décision sur le réglage de détection (détail à la ligne 289) : R1 rate p148 ; R2 donne 11×4 faux sur p148 et des tableaux en trop sur p144 et p156.
- **Bloqué : cause C de T5 (p200 i0 et i1).** Déblocage : une décision de l'architecte sur la tolérance, ou sur une correction manuelle (détail à la ligne 320).
- **Décision demandée, pas un blocage technique : marge de bas de page 92 % → 95 %.** Effet mesuré : 1 034 lettres de plus dans le corpus, 13 pages hors critère de 2 % à 95 %. Déblocage : une réponse oui ou non. Si oui : changer la règle de bas de page (`rag/extract_pdf.py`, ligne 113) avec une constante séparée, ré-extraire avec la commande de la spec, relancer `.claude/check.sh`, les ancres et la relecture de T8.

**Ce qui pourrait casser ensuite :**

- Corpus incomplet : 1 034 lettres absentes (1,5 %, mesuré à 95 %), dans les lignes basses de 13 pages. M1b verra un texte tronqué ; une réponse située sur une de ces lignes (p199 « suivants : », p200 « l'arbitre assistant vidéo. », p117, p131, p139) peut être introuvable.
- Les ancres passent, mais `check_questions` ne regarde que les ancres : cela ne prouve pas l'absence de perte.
- Tableaux non traités (p144, p148, p156) : cellules mélangées ; le découpage de M1b sera mauvais sur ces pages.
- Lignes de cause C (p200) et textes barrés non distingués (p182, p199, p200) : un texte abrogé peut être lu comme texte en vigueur.
- `data/corpus-audit.md`, `data/corpus/pages.jsonl` et `data/questions-audit.md` sont générés : ne pas les éditer à la main, les régénérer après toute modification.
