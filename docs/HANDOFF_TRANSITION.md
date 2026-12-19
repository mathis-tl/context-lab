# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-F) : `m6-fil-conducteur` : 7 correctifs d'audit pré-production hors Vercel (meta/favicon SVG carré, `overflow-x: clip` + scroll-snap vérifié, mobile ≤ 760/600/520 px, garde `dialog[open]` + `getBoundingClientRect`, mascotte sans `rx`, Base 1/2, geste tactile) ; 489 tests verts (`check.sh`) ; `SW=1366`, `SW=500`, hauteurs 626/718/631/629/510/569/639 px ; non commité.



## 1. Ce qui s'est passé

• **M6-F (`m6-fil-conducteur`, 19/12) :** 7 correctifs d'audit (`index.astro`, `global.css`, `Mascotte.astro`), 7 nouveaux tests + 2 adaptés dans `tests/test_site.py` (`489 passed`). Sondes Chrome headless : `SW=1366` (avant 1552), `SW=500` (avant 805 ; substitut 390 px), H2 scroll-snap intact (`sy=1560 ot=1560`), hauteurs ≤ 780 px.
• **M6-E5 (`m6-ecran5`, 19/12, codé par l'architecte à la demande de Mathis) :** `#ecran-5` : `table.grille-preuves` (5 séries × 30 questions, liens Langfuse), légende, paragraphe `.alerte-bruit` (`bruitBase`). Découverte : les deux runs `aucune` diffèrent sur 9 questions sur 30, plus que chaque méthode (2, 5, 2).
• **M6-E6 (`m6-ecran5`, 19/12) :** `#ecran-6` en 2 cadres (comment on mesure / ce qu'on ne peut pas conclure) ; `_construire_methode` ajoute `calibration` (M2, M3) et `bruit_repetition` (3 questions sur 30) à `results.json`. Plus aucune `carte-a-venir`.
• **M6-E4 (`m6-ecran4`, 19/12) :** remplacement de `carte-a-venir` dans `#ecran-4` par `.grille-fiches` (3 `article.carte.fiche-methode`, 3 colonnes >= 1100 px / 1 en dessous, 0 `<script>`), mini-schémas CSS (`SCHEMA_METHODES`), bilans (`2/0`, `4/1`, `1/1`) et changements calculés depuis `results.json` (`9` liens Langfuse au build, `8` `.cadre-coins` et `2` `carte-a-venir`), section à `900 px` (`566,4 px` de contenu à `1440 x 900`), `33` tests verts (`tests/test_site.py`).

• **M6-E1c (`m6-squelette`, 19/12) :** remplacement de `carte-a-venir` dans `#ecran-1` par `article.cadre-coins.schema-projet` en 4 pas (`Le règlement`, `L'agent`, `Le contexte reçu`, `Le banc d'essai`) calculés au build depuis `results.json` (`qidDemo`, `blocsDemo`, `questionDemo`, `noteRef`), animation `IntersectionObserver` (`12` lignes, état final visible sans JS et sous `prefers-reduced-motion: reduce`), `900 px` à `1440 x 900` (schéma `140,8 px`), `31` tests verts (`tests/test_site.py`) et build Astro `20` `.bloc-schema` / `230` `.bloc-chunk`.

• **M6-S1 (`m6-squelette`, 19/12) :** écran 1 recentré sur « Le projet » (cadre À venir M6-E1b), écran 2 « Résultats » en `.grille-resultats` (cartes politiques à gauche + graphique à droite, 900 px à 1440 x 900), titres des écrans 3 et 4 mis à jour, 25 tests verts (`tests/test_site.py`).
• **M6-E1b (`m6-squelette`, 19/12) :** écran 1 enrichi avec `.texte-projet` (texte technique par défaut + version non-tech basculée par `.btn-version` / touche `T`, interpolations `results.projet`, sans gras), cadre renommé « Schéma animé du projet », hauteurs ajustées sous `900 px` à `1440 x 900`, 28 tests verts (`tests/test_site.py`).

• **Écran 3 à deux barres (`site/src/pages/index.astro`, `site/src/styles/global.css`) :** ajout des libellés « Tous les retraits testés » (`data-barre="complet"`) et « Sans les neutres » (`data-barre="sans-neutres"`, `hidden` et `data-rempli="false"` au départ, dans son `.cadre-coins.cadre-barre`), suppression de `data-sans-neutres` (la barre du haut reste intacte). La 2e barre contient les 43 blocs `utile` + `genant` (38 + 5) suivis de `<span class="reste-barre" style="flex-grow: ${tokensNeutres}">` (`57 461` lu depuis `results.json`). Script inline de 29 lignes ouvrant la 2e barre au frame suivant (`700 ms`, instantané sous `prefers-reduced-motion: reduce`) et refermant après transition.

• **Mesure et tests (`tests/test_site.py`) :** hauteur mesurée en `1440 x 900` sous `npm run dev` à `557,6 px` de contenu (`900 px` de section, sans défilement interne), variable `--hauteur-barre` gardée à `72px`. Nouveau `test_site_ecran3_deux_barres` ; adaptation de `test_site_ecran3_structure`, `test_site_ecran3_mouvement` (borne à 30 lignes, `.bloc-chunk` et `.groupe-chunks`) et `test_site_cadre_coins_usage` (8 `.cadre-coins`). Mise à jour de `docs/specs/spec-m6-site.md`, `docs/STATE.md` et ce fichier.



## 2. Découvertes

• **Animation flexbox de la 2e barre :** forcer `flex-grow: 0 !important` uniquement sur `.bloc-chunk` dans `.groupe-chunks` n'anime pas la barre (dès que la somme interne dépasse `1`, les blocs remplissent 100 % du groupe). Appliquer aussi `flex-grow: 0 !important` sur `.groupe-chunks` quand `data-rempli="false"` assure la transition de `0` à `23,0 %` face à `.reste-barre`.

• **Build Astro :** `cd site && npm run build` produit `site/dist/index.html` avec `230` occurrences de `class="bloc-chunk"` (`187 + 43`).



## 3. Points en suspens

• **Validation visuelle :** Mathis doit juger sur `npm run dev` la lisibilité des 43 blocs sur `23,0 %` de largeur en `1440 x 900` et `390 px`, puis fusionner `m6-ecran3`.

• **M6-D1b (`m6-donnees-projet`) :** bloc `projet` ajouté à `lab/build_results.py` (`_construire_projet`) et `data/site/results.json` régénéré (81 142 octets, 4 clés existantes inchangées, 12 tests verts dans `tests/test_build_results.py`).

• **Écrans 4 à 6, build CI et captures Langfuse :** captures à prendre avant le 17/01/2027 (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.
