# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-19 (M6-M3 terminé sur `m6-maquette` : noms parlants et mécanismes des 3 méthodes).



## 1. Ce qui s'est passé

• **M6-M3 (local, 0 appel API) :** ajout de `NOMS_METHODES` et d'un garde `throw new Error` dans `site/src/pages/index.astro` pour afficher « Le tri » (`evaluer-m5`), « Le raccourci » (`fusion`) et « Le raccourci prudent » (`fusion-2`) avec leur phrase de mécanisme (`.mecanisme`), reléguer `code : <politique>` en bas de carte (`.code-technique` monospace dans `site/src/styles/global.css`) et renommer la référence `aucune` en « L'agent de base ».

• **Tests et docs :** 4 nouveaux tests dans `tests/test_site.py` (`test_site_noms_methodes`, `test_site_noms_couvrent_results`, `test_site_code_technique_secondaire`, `test_site_reference_renommee`), mise à jour de `docs/specs/spec-m6-site.md`, `docs/STATE.md` et du présent fichier.



## 2. Découvertes

• **Build Astro :** `cd site && npm run build` reconstruit 1 page statique sans erreur (`1 page(s) built`).

• **Contraste visuel :** les 3 cartes politiques restent en `.carte` (contour 2 px + ombre dure) face aux 7 `.cadre-coins` (contour 1 px + équerres 18 × 3 px) pour l'évaluation visuelle.



## 3. Points en suspens

• **Validation visuelle :** Mathis doit lancer `cd site && npm run dev` pour juger le rendu (dont les cartes sans débordement à 1280 px et 390 px), les coins carrés, les équerres et les nouveaux noms parlants avant d'ouvrir les tickets des écrans 2 à 6.

• **Build CI :** `npm ci && npm run build` vérifié manuellement ; l'ajout à `.github/workflows/` reste à trancher dans un ticket séparé.

• **Captures Langfuse avant le 17/01/2027** (fenêtre Hobby de 30 jours) et tâches manuelles dans `docs/STATE.md` §4.