# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-03 (clôture de M1 : PR #4 fusionnée dans `main`, `cc805f7`).



## 1. Ce qui s'est passé

• **M1b4 (gemma) et M1b5 (reprise des runs), commit `718708e` :** `google/embeddinggemma-300m` (768 dim, chunk entier, préfixes) remplace MiniLM ; cache sauvegardé après chaque lot, arrêt propre à 780 s (code 3), garde-fou de durée par caractères. `check.sh` : `203 passed, 3 skipped`, `.venv` 32 Mo.

• **Preuves Actions (0 appel API) :** run `46984583641` (échéance 20 s, code 3 après 256 textes sur 312 ; affiché en rouge dans Actions car le code 3 fait échouer le job, c'est voulu) puis run `46985891650` (reprise : `fixed-400` 96 calculés, 256 en cache, 7 min 33 s en tout dont 5 min de tests réels) ; 5 tests réels R-G1 à R-G5 verts ; `recall@5` sur 40 questions = 0,650 (`fixed-400`), 0,675 (`fixed-800`), 0,875 (`fixed-1600`), 0,725 (`structure`).

• **Provenance et licence :** poids `onnx-community/embeddinggemma-300m-ONNX` (non gated) via `fastembed` 0.9.1 ; licence « gemma » acceptée par Mathis le 02/12, conditions non relues par l'IA.

• **Fusion :** PR #4 fusionnée par commande de Mathis (`cc805f7`). Conflit initial sur `embed-eval.yml` et `option-c-eval.yml` (anciennes versions sur `main` via PR #2 et #3), résolu en gardant la version de `m1-rag` (merge `3cfb573`).

• **Méthode :** les tests réels ont tourné avant le commit final grâce à une branche jetable (`m1b4-m1b5-test`, supprimée), puis un commit unique sur `m1-rag`.



## 2. Points en suspens

• **M2 non démarré :** voir `docs/STATE.md` §3 (sonde d'abord, aucun ticket rédigé). Les tickets M1b4 et M1b5 sont dans `.agent-work/` (non versionné) ; le compte-rendu bilingue de M1b4 est perdu (écrasé par M1b5).

• **Non vérifié :** `option-c-eval.yml` modifié mais jamais relancé ; taille du cache JSON des runs non lue ; conditions Gemma à relire avant publication du dépôt.

• **Marge statistique :** 40 questions, une question = 2,5 points ; seul l'écart de `fixed-1600` aux autres variantes est net (35 questions retrouvées sur 40 contre 26 pour `fixed-400`). Aucun intervalle de confiance n'est conservé dans le dépôt : à recalculer par un script versionné si on veut l'annoncer.

• **Choix de la taille de chunk :** renvoyé à M5.

• **Local :** démarrer depuis `main` à jour (`git checkout main && git pull`). Un `CLAUDE.md` plus ancien (100 lignes) apparaît tant que `main` local est en retard sur `origin/main`.

• **Hygiène (Mathis) :** URL du PDF IFAB dans `data/corpus/SOURCE.md`, clé de test du 27/11 à vérifier révoquée, relancer `quota-probe` depuis `main`, suppression éventuelle des branches `m1-rag`, `option-c-workflow`, `ci/embed-eval-workflow`, `docs/rules-etat`, `docs/passation-m1-cloture`.
