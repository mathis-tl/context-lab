# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-E3b terminé sur `m6-ecran3` : neutres de l'écran 3 en gris plein `#c4c4be`).



## 1. Ce qui s'est passé

• **Couleurs des chunks (`site/src/styles/global.css`) :** ajout de `--chunk-utile: var(--pol-fusion)`, `--chunk-neutre: #c4c4be` (gris plein sans hachure ni `box-shadow` inset sur `.bloc-chunk` et `.pastille-chunk`) et `--chunk-genant: var(--pol-evaluer)`, transition `flex-grow 700 ms` sur `.bloc-chunk` et `.groupe-chunks` désactivée sous `prefers-reduced-motion: reduce`, et `:focus-visible` sur `.btn-retirer`.

• **Écran 3 (`site/src/pages/index.astro`) :** remplacement de `.carte-a-venir` par la barre horizontale (`72 px`) des 187 retraits de `results.chunks.retraits` groupés (`utile`, `neutre`, `genant`), légende calculée depuis `results.chunks.resume` et `results.chunks.tokens`, bouton « Retirer les neutres » (`N`, masqué sans JS) avec ligne d'état dynamique préremplie au build (`23,0 %` restants), avertissement d'honnêteté et script inline de 21 lignes.

• **Tests et docs :** 4 nouveaux tests dans `tests/test_site.py` (`test_site_ecran3_donnees`, `test_site_ecran3_structure`, `test_site_ecran3_couleurs`, `test_site_ecran3_mouvement`), ajustement de `test_site_cadre_coins_usage` (4 → 3 `.carte-a-venir`) et de `test_site_ecran2_structure` (écrans 4 à 6), mise à jour de `docs/specs/spec-m6-site.md`, `docs/STATE.md` et ce fichier.



## 2. Découvertes

• **Build Astro :** `cd site && npm run build` produit `site/dist/index.html` (`40 173` octets, `187` occurrences de `class="bloc-chunk"`).

• **`test_site_ecran2_structure` :** la boucle `range(3, 7)` exigeait encore `.carte-a-venir` dans `#ecran-3` ; passée à `range(4, 7)` en cohérence avec `test_site_cadre_coins_usage`.



## 3. Points en suspens

• **Validation visuelle :** Mathis doit lancer `cd site && npm run dev` pour juger la barre des 187 chunks, le bouton/touche `N` et la légende à 1280 px et 390 px.

• **Écrans 4 à 6, build CI et captures Langfuse :** captures à prendre avant le 17/01/2027 (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.
