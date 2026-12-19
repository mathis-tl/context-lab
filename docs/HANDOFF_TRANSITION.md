# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-M2 terminé sur `m6-maquette` : coins carrés et cadres `.cadre-coins`).



## 1. Ce qui s'est passé

• **M6-M2 (CSS seul, local, 0 appel API) :** suppression de tout `border-radius` non nul (`--rayon: 0`, `.pastille-couleur` et `.touche` à `0`) dans `site/src/styles/global.css`.

• **Nouvelle classe `.cadre-coins` :** bordure `1px solid var(--ink)`, fond `#ffffff`, sans ombre, 8 `linear-gradient` (`--coin: 18px`, `--coin-epais: 3px`) en `background-image` avec `background-repeat: no-repeat` sur les 4 coins. Appliquée dans `site/src/pages/index.astro` aux 2 `.carte-definition` et 5 `.carte-a-venir` (les 3 `.carte-politique` gardent `.carte`).

• **Tests et docs :** 3 nouveaux tests dans `tests/test_site.py` (`test_site_sans_coins_arrondis`, `test_site_cadre_coins_css`, `test_site_cadre_coins_usage`), mise à jour de `docs/specs/spec-m6-site.md`, `docs/STATE.md` et du présent fichier.



## 2. Découvertes

• **Build Astro :** `cd site && npm run build` reconstruit 1 page statique sans erreur (`1 page(s) built`).

• **Contraste visuel :** les 3 cartes politiques restent en `.carte` (contour 2 px + ombre dure) face aux 7 `.cadre-coins` (contour 1 px + équerres 18 × 3 px) pour l'évaluation visuelle.



## 3. Points en suspens

• **Validation visuelle :** Mathis doit lancer `cd site && npm run dev` pour juger les coins carrés, les équerres à 100 % et 200 % de zoom et le contraste entre les deux familles de cadres avant d'ouvrir les tickets des écrans 2 à 6.

• **Build CI :** `npm ci && npm run build` vérifié manuellement ; l'ajout à `.github/workflows/` reste à trancher dans un ticket séparé.

• **Captures Langfuse avant le 17/01/2027** (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.