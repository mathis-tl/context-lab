# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-E2 terminé sur `m6-ecran2` : couleurs rouge/vert/noir et écran 2 « Qualité contre tokens »).



## 1. Ce qui s'est passé

• **Couleurs (`site/src/styles/global.css`) :** `--pol-evaluer` passé à `#e5352b` (rouge), `--pol-fusion` à `#12a36b` (vert), `--pol-fusion-2` à `#1d1d1b` (noir) ; ancien bleu `#2f6bff` supprimé.

• **Écran 2 (`site/src/pages/index.astro`) :** remplacement de la carte « À venir » par un graphique SVG inline (`viewBox="0 0 640 400"`, `role="img"`, dans `.cadre-coins`) calculé au build depuis `results.paires` : axe horizontal `50`–`105 %` orienté vers la gauche, axe vertical tronqué `0,5`–`0,8` avec grille par `1/30`, référence « L'agent de base » et 3 carrés `14 px` liés à `#ecran-4` avec `<title>`, animation de glissement `600 ms` via `IntersectionObserver` (< 20 lignes).

• **Tests et docs :** 4 nouveaux tests dans `tests/test_site.py` (`test_site_couleurs_politiques`, `test_site_ecran2_donnees`, `test_site_ecran2_structure`, `test_site_ecran2_mouvement`), ajustement de `test_site_cadre_coins_usage` (5 → 4 `.carte-a-venir`), mise à jour de `docs/specs/spec-m6-site.md`, `docs/STATE.md` et ce fichier.



## 2. Découvertes

• **Build Astro :** `cd site && npm run build` construit 1 page statique (`dist/index.html`, `13 394` octets, 8 `<rect>`/`<circle>`, 4 `<a href="#ecran-4"`).

• **`test_site_cadre_coins_usage` :** l'ancien test exigeait 5 `.carte-a-venir`, incompatible avec H3 qui retire celle de `#ecran-2` ; mis à jour à 4 pour garder les 7 `.cadre-coins` verts dans `check.sh`.



## 3. Points en suspens

• **Validation visuelle :** Mathis doit lancer `cd site && npm run dev` pour juger l'écran 2 à 1280 px et 390 px (lisibilité, étiquettes non chevauchantes, focus clavier et glissement).

• **Écrans 3 à 6, build CI et captures Langfuse :** captures à prendre avant le 17/01/2027 (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.