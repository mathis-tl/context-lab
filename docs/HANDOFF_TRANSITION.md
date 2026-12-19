# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-M1 terminé sur `m6-maquette` : maquette réelle Astro du site).



## 1. Ce qui s'est passé

• **M6-M1 (local, 0 appel API) :** squelette Astro `7.5.2` statique dans `site/` (`package.json`, `package-lock.json`, `astro.config.mjs`, `global.css`, `Mascotte.astro`, `index.astro`), règles ajoutées dans `.gitignore` (`node_modules/`, `site/dist/`, `site/.astro/`), et 7 tests dans `tests/test_site.py`.

• **Écran 1 complet :** titre surligné en jaune sans image (`clip-path` + rotation −0,5°), 2 cartes « En clair », 3 cartes politiques lues depuis `data/site/results.json` à la construction, bouton vers `#ecran-5`, raccourcis clavier `1`–`6`, écrans 2–6 en cadres « À venir », mascotte surligneur sur rail droit.



## 2. Découvertes

• **Poids et build local :** `site/node_modules` pèse 173 Mo (283 paquets) ; `npm run build` génère 1 page statique (`site/dist` de 16 Ko) en moins d'une seconde.

• **Sans ressource externe :** l'absence d'attribut `xmlns="http://www.w3.org/2000/svg"` sur le `<svg>` HTML5 évite toute URL `http://` dans `site/src/`.



## 3. Points en suspens

• **Validation visuelle (H9) :** Mathis doit lancer `cd site && npm run dev` pour juger la D.A sur du réel avant d'ouvrir les tickets des écrans 2 à 6.

• **Build CI (H8) :** `npm ci && npm run build` vérifié manuellement ; l'ajout à `.github/workflows/` reste à trancher dans un ticket séparé.

• **Captures Langfuse avant le 17/01/2027** (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.