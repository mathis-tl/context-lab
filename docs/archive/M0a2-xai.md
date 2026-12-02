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

- [x] Chaque chiffre xAI a une URL et une date de lecture réelle, avec unité.
- [x] Le coût de 300 appels est calculé en dollars avec ses hypothèses visibles.
- [x] Section « Rôles » présente avec les trois répartitions.
- [x] Aucun appel API, aucune clé utilisée.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :** xAI remplace Groq dans `docs/stack.md` (agent provisoire `grok-4.3`) ; 300 appels agent coûtent 1,50 $ à 2,70 $ sur le crédit de 5 $, et aucun appel API n'a été fait.

**Tâches :**
- [x] T1 : relevé xAI fait sur la documentation officielle (modèles, débit, facturation, interface, données), lu le 2026-11-27. Conditions d'utilisation non lues (HTTP 403).
- [x] T2 : coût calculé en dollars, hypothèses écrites (voir `docs/stack.md`, section 2).
- [x] T3 : `docs/stack.md` mis à jour (tableau, budget, section Rôles, alternatives, points non vérifiés, fiche des clés, configuration). 143 lignes.

**Fichiers créés ou modifiés :**
- `docs/stack.md` (modifié, 143 lignes)
- `specs/M0a2-xai.md` (section Rapport et cases cochées uniquement)

Aucun script, aucun fichier dans le dépôt en dehors de ces deux fichiers.

**Chiffres mesurés / lus / estimations :**

Lus (docs.x.ai, 2026-11-27) :
- Modèles et prix, par million de tokens, moins de 200 000 tokens : `grok-4.3`, `grok-4.20-*` 1,25 $ entrée / 2,50 $ sortie / 0,20 $ cache ; `grok-4.5`, `grok-4.6`, `grok-4.7` 2,00 $ / 6,00 $ (cache 0,30 à 0,50 $). Source : https://docs.x.ai/docs/models
- Contexte : 1 000 000 tokens (`grok-4.3`, `grok-4.20-*`), 500 000 tokens (`grok-4.5` à `grok-4.7`).
- Débit T0 (défaut, dépense < 50 $) : `grok-4.3` 37 requêtes/s et 10 M tokens/min ; `grok-4.6`/`4.7` 150 requêtes/s et 50 M tokens/min. RPM et RPD non publiés ; en-têtes de quota non publiés. Source : https://docs.x.ai/docs/rate-limits
- Palier : T1 à 50 $ de revenus cumulés ; le crédit de 5 $ reste en T0 ; un palier ne redescend jamais.
- Facturation : post-payé désactivé par défaut (limite 0 $) ; sans lui, requêtes rejetées à épuisement du crédit. Recharge automatique : seuil, montant minimum 5 $, plafond mensuel ; chemin de menu et désactivation non publiés. Source : https://docs.x.ai/docs/key-information/billing
- Interface : URL de base `https://api.x.ai/v1` (dans les exemples de code uniquement) ; variable `XAI_API_KEY` ; création de clé sur https://console.x.ai/team/default/api-keys ; compatibilité SDK OpenAI non affirmée en toutes lettres (exemples avec le SDK OpenAI). Source : https://docs.x.ai/docs/quickstart
- Données : rétention 30 jours chiffrée (audit en cas d'abus), pas d'entraînement sans autorisation explicite, ZDR par équipe activé par un admin. Source : https://docs.x.ai/developers/faq/security

Estimations (calculées, pas mesurées) :
- Hypothèses : agent 3 000 tokens entrée / 500 sortie ; juge 800 / 200 (estimation de cette session) ; pas de cache ; tokens de raisonnement non comptés.
- Agent, moins cher : 0,005 $ par appel ; 300 appels = 1,50 $ (30 % du crédit) ; crédit max 1 000 appels.
- Agent, plus cher : 0,009 $ par appel ; 300 appels = 2,70 $ (54 %) ; crédit max 555 appels.
- Juge, moins cher : 0,0015 $ par appel ; 300 appels = 0,45 $ (9 %) ; crédit max 3 333 appels.
- Juge, plus cher : 0,0028 $ par appel ; 300 appels = 0,84 $ (17 %) ; crédit max 1 785 appels.
- Agent et juge sur xAI : 1,95 $ à 3,54 $ (39 % à 71 %).
- Volume de tokens : 300 × 3 500 ≈ 1,05 M (agent) et 300 × 1 000 ≈ 0,3 M (juge), sous les limites T0.

Vérification exécutée : `wc -l docs/stack.md` donne 143 ; `grep -c "2026-11-27" docs/stack.md` donne 14 ; `grep -n -i groq docs/stack.md` ne donne que la mise à jour (ligne 6) et l'alternative écartée (ligne 87) ; `git status --short` ne montre que `M docs/stack.md`.

**Dépendances ajoutées :** aucune.

**Appels API consommés :** 0. Aucune clé demandée, lue ou utilisée. Seules des pages de documentation ont été lues (WebFetch et WebSearch).

**Écarts avec la spec et raisons :**
- Conditions d'utilisation xAI (https://x.ai/legal/terms-of-service) : HTTP 403, non lues. L'usage des données repose donc sur la seule FAQ sécurité ; signalé dans les points non vérifiés.
- Le nom « SpaceXSI » apparaît dans la FAQ sécurité à la place de « xAI ». Signalé, non tranché.
- L'endpoint `https://us.api.x.ai/v1` vient d'un extrait de recherche, non lu sur la page ; signalé.
- Restrictions de clé (IP, datacenter, GitHub Actions) : rien trouvé ; marqué « non publié ».
- Modèle provisoire `grok-4.3` : choisi parce qu'il a le prix le plus bas relevé et un contexte de 1 M tokens. Les capacités des variantes (raisonnement ou non) n'ont pas été lues ; c'est un choix provisoire à valider par Mathis.
- Les liens Groq (console.groq.com) sont repris des lectures de M0a, non relues aujourd'hui.
- Les lignes Gemini du juge sont inchangées : la spec ne tranche pas les rôles.
- Critères d'acceptation : cochés. Preuve : chaque chiffre xAI a une URL et une date de lecture dans le tableau ou dans la liste ci-dessus ; coût calculé avec hypothèses ; section Rôles présente avec les trois répartitions ; 0 appel API.

**Bloqué :** rien de bloquant pour cette spec. Pour aller plus loin, Mathis doit vérifier dans la console la recharge automatique et son plafond (https://console.x.ai/team/default/billing) : le chemin et la désactivation ne sont pas publiés.

**Ce qui pourrait casser ensuite :**
- Le probe M0b doit confirmer les en-têtes de quota xAI et la compatibilité OpenAI (`base_url` `https://api.x.ai/v1`) avant tout code.
- Si la recharge automatique est active, un achat peut dépasser 5 $ ; le plafond de 5 $ ne tient que si elle est désactivée ou bornée.
- Les prix et paliers xAI peuvent changer ; les chiffres datent du 2026-11-27.
- Le choix du juge doit rester différent de celui de l'agent (règle de `projet.md`) ; l'option C des rôles le garantit en prenant deux modèles xAI.
- Les RPM et RPD xAI ne sont pas publiés : le budget ne couvre que la dépense en dollars, pas les limites par minute.
