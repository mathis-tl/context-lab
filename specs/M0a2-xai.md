# Spec M0a2 : ajout de xAI (Grok) à `docs/stack.md`

**Jalon :** M0, complément de `specs/M0a-stack.md`. Décision de Mathis (2026-11-27) : Groq est inaccessible, Mathis a une clé xAI avec 5 dollars de crédit prépayé, et il a ajouté l'exception dans `CLAUDE.md` (règle « Coût zéro »).
**Exécutant :** petit modèle. Aucune écriture de code.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter.
**Appels API consommés :** 0. Ne demande aucune clé, n'en utilise aucune, ne tente aucun appel : lecture de documentation uniquement.

## But

Remplacer Groq par xAI dans `docs/stack.md` avec des chiffres officiels datés, et calculer combien de dollars coûte l'expérience, pour que Mathis choisisse les rôles (agent, juge) en connaissance de cause.

## Règles de recherche

Les mêmes que dans `specs/M0a-stack.md` : sources officielles de xAI uniquement (documentation, page des modèles et des prix, console, conditions d'utilisation), chaque chiffre avec son unité, son modèle, son URL, sa date de lecture réelle (`AAAA-MM-JJ`) ; « non publié » si absent, jamais de valeur de mémoire.

## Tâches

### T1 : Relever pour xAI

| À relever | Détail |
| --- | --- |
| Modèles texte utilisables par API | Identifiant exact, taille de contexte, et lequel est le moins cher pour un agent et pour un juge |
| Prix | Dollars par million de tokens, en entrée et en sortie (et pour les tokens en cache si la page le publie) |
| Limites de débit | Requêtes par minute et tokens par minute par modèle et par palier ; ce que le palier de Mathis (crédit prépayé) implique |
| Interface | URL de base de l'API ; compatibilité avec le format OpenAI si la documentation l'affirme ; nom de la variable d'environnement de la clé donné par la documentation |
| En-têtes de quota | Présence documentée ou non (à confirmer par le probe M0b) |
| Recharge automatique | Où elle se règle dans la console et comment la désactiver, d'après la documentation officielle (Mathis doit pouvoir la vérifier lui-même) |
| Données | Ce que les conditions officielles disent de l'usage des données envoyées par API (entraînement, rétention) |
| Usage depuis GitHub Actions / dépôt public | Une restriction éventuelle sur les clés ou sur les IP de datacenter, si la documentation en parle |

### T2 : Calcul du coût (en dollars)

- Hypothèse écrite noir sur blanc et marquée « estimation » : tokens d'entrée et de sortie moyens par appel (par exemple 3 000 en entrée et 500 en sortie ; tu peux proposer d'autres valeurs si tu les justifies par `projet.md`).
- Pour 300 appels (estimation de `projet.md`) : coût en dollars selon le modèle le moins cher et selon le plus cher relevés, et part du crédit de 5 dollars que cela représente (formule écrite).
- Dire combien d'appels le crédit de 5 dollars permet au maximum avec chaque modèle, avec le calcul.
- Séparer le coût d'un rôle « agent » (appels longs) de celui d'un rôle « juge » (appels courts) si le calcul diffère.

### T3 : Mettre à jour `docs/stack.md`

- Remplacer les lignes Groq par xAI (tableau de décision, budget, fiche des clés, configuration de fournisseur). Ne supprime pas le travail sur Groq : déplace-le en « Alternatives écartées » avec la raison « inaccessible pour Mathis le 2026-11-27 ».
- Ajouter une section **Rôles** : trois répartitions possibles (xAI agent et Gemini juge ; Gemini agent et xAI juge ; deux modèles xAI différents), chacune avec ses effets sur la dépense en dollars et sur la dépendance aux quotas Gemini non publiés. Tu ne tranches pas : tu proposes, Mathis choisit.
- Ajouter une ligne de budget : plafond de dépense de 5 dollars (exception de `CLAUDE.md`), avec la mention « recharge automatique à vérifier par Mathis ».
- Conserver la limite de 250 lignes. Mettre à jour « Points non vérifiés ».

## Critères d'acceptation

- [ ] Chaque chiffre xAI a une URL et une date de lecture réelle, avec unité.
- [ ] Le coût de 300 appels est calculé en dollars avec ses hypothèses visibles.
- [ ] Section « Rôles » présente avec les trois répartitions.
- [ ] Aucun appel API, aucune clé utilisée.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T1
- [ ] T2
- [ ] T3

**Fichiers créés ou modifiés :**

**Chiffres mesurés / lus / estimations :**

**Dépendances ajoutées :** (attendu : aucune)

**Appels API consommés :** (attendu : 0)

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
