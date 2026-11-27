# Spec M0a : recherche de la stack et `docs/stack.md`

**Jalon :** M0 (stack et quotas), partie 1 sur 2. La partie 2 est `specs/M0b-quota-probe.md` (elle dépend de cette partie, une fois validée par Mathis).
**Exécutant :** petit modèle. Aucune écriture de code applicatif dans cette spec.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter (la session d'architecture s'en charge).
**Appels API du projet consommés par cette spec :** 0 (lecture de documentation uniquement, aucune clé utilisée).

## But

Produire `docs/stack.md` : une ligne par brique avec le choix proposé, la raison, les limites gratuites relevées, l'URL de la source et la date de lecture. Mathis valide ensuite la stack ; tu ne la décides pas, tu la proposes avec des preuves.

## Règles de recherche (impératives)

1. Sources officielles uniquement : documentation et pages de tarification / limites du fournisseur lui-même, dépôt officiel du paquet (PyPI, GitHub du projet). Un blog, un forum ou un résumé tiers n'est jamais une source de chiffre.
2. Chaque chiffre est noté avec : ce qu'il mesure, son unité (requêtes par minute, requêtes par jour, tokens par minute, tokens par jour, Mo), le modèle ou le palier concerné, l'URL exacte, la date de lecture (format `AAAA-MM-JJ`, date réelle du jour de la lecture).
3. Si une limite n'est pas publiée par la source officielle : écrire « non publié » et le dire dans la section « Points non vérifiés ». Ne jamais la déduire de mémoire.
4. Les identifiants de modèle (le nom exact passé à l'API) sont recopiés tels que la documentation les donne ce jour-là, car ils changent vite.
5. Une offre gratuite qui exige une carte bancaire, ou qui n'autorise pas l'usage par un projet public, est écartée (contrainte « coût zéro » de `CLAUDE.md`). À noter dans « Alternatives écartées ».

## Tâches

### T1 : LLM de l'agent et LLM juge

- Candidats : l'offre gratuite de Groq et celle de Gemini (API de Google AI Studio). Tu peux en ajouter un troisième seulement s'il est nommé dans une source officielle comme ayant une offre gratuite sans carte, et tu le signales dans le rapport.
- À relever pour chaque candidat et chaque modèle gratuit pertinent : requêtes par minute, requêtes par jour, tokens par minute, tokens par jour (selon ce que la source publie), taille maximale du contexte, présence d'en-têtes de quota dans les réponses (à marquer « à confirmer par le probe M0b » : tu ne peux pas le savoir sans appel).
- Règle de choix pour le juge : un modèle différent de celui de l'agent (éviter qu'un modèle se juge lui-même). Dire si c'est un autre modèle du même fournisseur ou un autre fournisseur, et ce que cela change pour le quota (les quotas sont-ils comptés par modèle ou par projet ?).
- Règle de suffisance : une expérience complète demande environ 300 appels répartis en 3 ou 4 lots (estimation de `projet.md`, à ne pas présenter comme mesurée). Pour chaque choix, calculer si le quota quotidien relevé couvre ces 300 appels, et le dire en une ligne avec le calcul.

### T2 : Embeddings

- Candidats : l'API Gemini Embedding, et `fastembed` (ONNX, sans PyTorch).
- À relever : pour l'API, les limites gratuites (même format qu'en T1) et la dimension des vecteurs ; pour `fastembed`, la liste des modèles supportés, leur support du français (source officielle du modèle), et leur poids.
- **Mesure obligatoire du poids de `fastembed`** (la contrainte disque de `CLAUDE.md` l'exige) : dans un environnement jetable `$CLAUDE_JOB_DIR/tmp/venv-fastembed` (jamais `.venv` du dépôt), faire `uv venv` puis `uv pip install fastembed`, puis `du -sh` sur le dossier. Vérifier qu'aucun paquet `torch` n'est installé (`uv pip list`). Télécharger un modèle d'embeddings, mesurer aussi son dossier de cache avec `du -sh`. Coller les sorties dans le rapport. Supprimer cet environnement jetable à la fin.
- Dans GitHub Actions le poids local ne compte pas, mais le temps de téléchargement du modèle et d'installation compte : le noter comme « à mesurer dans Actions » sans inventer de valeur.

### T3 : Base vectorielle

- Candidats : LanceDB et sqlite-vec.
- À relever : un seul fichier ou dossier, aucun serveur, disponibilité de roues (wheels) pour macOS arm64 et Linux x86_64 (source : page PyPI officielle, onglet des fichiers), version actuelle, licence.
- **Mesure obligatoire du poids** de chacun avec la même méthode qu'en T2 (environnement jetable séparé par candidat, `du -sh`, liste des paquets installés). Noter si l'un des deux tire `pyarrow` ou `numpy` et le poids que cela ajoute.

### T4 : LangGraph, Astro, Vercel, GitHub Actions

- LangGraph (imposé) : version actuelle (PyPI), version Python requise, poids mesuré comme en T2.
- Astro statique sur Vercel Hobby : limites de l'offre Hobby pertinentes pour un site statique sans appel API (déploiements, bande passante, usage commercial autorisé ou non : source officielle de Vercel).
- GitHub Actions sur dépôt public : minutes gratuites, durée maximale d'un job, durée maximale d'un workflow, rétention des artefacts, taille maximale d'un cache (source : documentation officielle GitHub).

### T5 : Fiche d'obtention des clés

Pour chaque fournisseur d'API retenu ou finaliste (T1, T2) : URL officielle de création de clé, présence ou non d'une carte bancaire demandée, et le nom du secret GitHub à utiliser (convention : `GROQ_API_KEY`, `GEMINI_API_KEY`). Tu ne crées aucune clé et tu n'en demandes aucune.

### T6 : Écrire `docs/stack.md`

Structure du fichier :

1. **Tableau de décision.** Colonnes : Brique | Choix proposé | Raison | Limites gratuites relevées (avec unité et modèle) | Poids mesuré (Mo) | Source (URL) | Date de lecture. Une ligne par brique : LLM agent, LLM juge, embeddings, base vectorielle, agent (LangGraph), site, exécution (GitHub Actions).
2. **Budget.** Tableau : appels prévus (300, estimation de `projet.md`) contre quota quotidien relevé, par fournisseur retenu, avec le calcul.
3. **Alternatives écartées**, une ligne chacune avec la raison.
4. **Points non vérifiés**, y compris tout ce qui sera mesuré par le probe M0b (en-têtes de quota, comportement exact du 429, latence).
5. **Fiche des clés** (sortie de T5).
6. **Configuration de fournisseur** : la liste des valeurs qui changent quand on change de fournisseur (identifiant de modèle, URL de base, nom du secret, requêtes par minute). Elle servira à M0b pour que changer de fournisseur tienne en une ligne de configuration.

Le fichier doit rester sous 250 lignes. Docstrings : sans objet (pas de code).

## Critères d'acceptation

- [ ] Chaque ligne du tableau de décision a une URL et une date de lecture réelle.
- [ ] Aucun chiffre sans unité ni modèle associé.
- [ ] Poids mesurés (`du -sh`) pour `fastembed`, LanceDB, sqlite-vec et LangGraph, sorties collées dans le rapport.
- [ ] Les environnements jetables sont supprimés ; aucun `.venv` n'a été créé dans le dépôt.
- [ ] Section « Points non vérifiés » présente et honnête.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T1
- [ ] T2
- [ ] T3
- [ ] T4
- [ ] T5
- [ ] T6

**Fichiers créés ou modifiés :**

**Commandes de mesure et sorties :**

**Chiffres mesurés / estimations :**

**Dépendances ajoutées au dépôt (nom, poids) :** (attendu : aucune)

**Appels API consommés :** (attendu : 0)

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
