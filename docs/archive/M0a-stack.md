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

> Note de la session d'architecture (2026-11-27) : le blocage « worktree verrouillé » décrit ci-dessous est résolu (worktree supprimé, réglage `bgIsolation: none` ajouté). `docs/stack.md` a été copié tel quel depuis le brouillon de l'exécutant.

**Résultat en une phrase :** la stack est proposée et sourcée (`docs/stack.md` en brouillon), mais le fichier n'a pas pu être écrit dans le worktree `m0-stack-quotas` ni les cases de la spec cochées, car ce worktree est verrouillé par une session vivante (pid 18795).

**Bloqué :** écriture dans `/Users/mathistelle/context-projet/.claude/worktrees/m0-stack-quotas` (`docs/stack.md`, section Rapport et cases de `specs/M0a-stack.md`).
- Cause : `EnterWorktree` a refusé l'entrée avec « belongs to another running Claude Code session (locked: "claude session m0-stack-quotas (pid 18795 start Fri Nov 27 14:30:58 2026)") ». `ps` confirme que le pid 18795 tourne (`claude bg-spare`). `git worktree list` affiche `locked`.
- Ce qui débloquerait : libérer le verrou (fin de la session 18795, ou décision de Mathis) ; ensuite, copier `$CLAUDE_JOB_DIR/tmp/docs/stack.md` dans `docs/stack.md` du worktree et reporter ce rapport dans la spec.
- Je n'ai pas forcé le verrou ni écrit dans le worktree.

**Tâches :**
- [x] T1 : sources lues, choix proposés, budget non calculable (quotas gratuits non publiés).
- [x] T2 : fastembed installé et mesuré ; modèle téléchargé ; liste des modèles lue ; français non confirmé.
- [x] T3 : LanceDB et sqlite-vec installés et mesurés ; résolution Linux x86_64 vérifiée.
- [x] T4 : LangGraph mesuré ; limites Vercel Hobby et GitHub Actions lues.
- [x] T5 : URL de création de clé vérifiées ; cartes bancaires et secrets notés. Aucune clé créée.
- [x] T6 : brouillon écrit dans `$CLAUDE_JOB_DIR/tmp/docs/stack.md` (sections 1 à 6). Non copié dans le worktree (verrou).

**Fichiers créés ou modifiés :**
- Dans le dépôt : aucun. Aucun `.venv` (vérifié : 0). `git status` du worktree : vide.
- Hors dépôt : `/Users/mathistelle/.claude/jobs/586bba7e/tmp/docs/stack.md` (brouillon, 6 sections) ; `/Users/mathistelle/.claude/jobs/586bba7e/tmp/docs/rapport-M0a.md` (ce rapport).

**Commandes de mesure et sorties (mesurées) :**

fastembed (venv jetable, Python 3.12.1 arm64) :
```
du -sh venv-fastembed           -> 147M   (avant téléchargement du modèle)
uv pip list : fastembed 0.9.1, numpy 2.5.5, onnxruntime 1.32.0, tokenizers 0.23.3 ; 30 lignes
grep -ic "^torch " -> 0
du -sh venv-fastembed (après)   -> 155M
du -sh fe-cache (modèle paraphrase-multilingual-MiniLM-L12-v2) -> 240M
dimension vecteur : 384
liste supportée : 41 modèles ; multilingues : paraphrase-multilingual-MiniLM-L12-v2 (384, 0.22 Go), paraphrase-multilingual-mpnet-base-v2 (768, 1.0 Go), multilingual-e5-large (1024, 2.24 Go), minishlab/potion-multilingual-128M (256, 0.512 Go)
```

LanceDB (venv jetable) :
```
du -sh venv-lancedb -> 317M
pyarrow -> 125M (pyarrow 26.0.1) ; numpy -> 22M (2.5.5) ; pydantic -> 2,0M (2.14.4)
lancedb 0.41.0 ; 16 paquets
```

sqlite-vec (venv jetable) :
```
du -sh venv-sqlite-vec -> 256K
uv pip list : sqlite-vec 0.1.9 (seul paquet)
```

LangGraph (venv jetable) :
```
du -sh venv-langgraph -> 31M
langgraph 1.2.24, langchain-core 1.8.5, pydantic 2.14.4 ; 38 paquets
```

Résolution Linux x86_64 (dry-run uv, `--python-platform x86_64-manylinux_2_28 --python-version 3.12`) : OK pour lancedb, sqlite-vec, fastembed, langgraph. Présence exacte du wheel x86_64 sur la page PyPI : non vérifiée (JSON tronqué).

Lectures officielles : pages Groq (rate-limits, models, billing-faqs, quickstart, pricing) ; pages Gemini (aistudio.google.com/docs/rate-limits, models, embeddings, pricing, api-key ; redirections depuis ai.google.dev) ; Vercel (plans/hobby, limits/fair-use-guidelines, legal/terms) ; GitHub (actions/reference/limits, billing) ; PyPI JSON (fastembed, lancedb, sqlite-vec, langgraph) ; HF (paraphrase-multilingual-MiniLM-L12-v2).

**Chiffres mesurés / estimations :**
- Mesurés : poids des venvs et des caches ci-dessus ; versions installées ; dimension 384 ; résolution Linux.
- Estimation (non mesurée) : 300 appels (repris de `projet.md`).
- Lus sur pages officielles, non mesurés : limites Vercel Hobby, GitHub (6 h, 35 jours, 10 Go, 20 jobs Free), Groq plan Developer (gpt-oss-120b : 30 RPM, 1 000 RPD, 8 000 TPM, 200 000 TPD), Gemini embeddings 3072 dimensions par défaut.

**Dépendances ajoutées au dépôt :** aucune.

**Appels API consommés :** 0 (aucune clé utilisée ; lectures de documentation et téléchargement HF du modèle d'embeddings, hors API du projet).

**Écarts avec la spec et raisons :**
1. Écriture dans le worktree impossible (verrou actif, voir « Bloqué »). Brouillon dans le dossier de job à la place.
2. Cases de la spec non cochées pour la même raison. Le rapport est ici, pas dans la spec.
3. Quotas gratuits Groq et Gemini non publiés dans les pages lues. Aucun calcul de couverture possible (exigé en T1).
4. Le modèle `llama-3.3-70b-versatile` n'est pas dans le tableau de quotas lu. Le choix reste provisoire.
5. Le juge est pris chez un autre fournisseur (Gemini) pour éviter tout doute sur la séparation des quotas.
6. Le nom « Gemini Decision 1 » est la seule ligne numérique gratuite trouvée pour Gemini. Non utilisé faute d'identifiant confirmé.
7. Les environnements jetables (venvs et cache) sont supprimés en fin d'exécution (voir ci-dessous).

**Ce qui pourrait casser ensuite :**
- Les identifiants de modèles Gemini (`gemini-3.1-flash-lite`, `gemini-embedding-2`) et Groq changent vite. Les recopier au moment de M0b.
- Le choix Groq repose sur un modèle non vérifié pour le gratuit. Si le quota gratuit est trop bas, le budget de 300 appels ne tiendra pas.
- Usage du gratuit Gemini : les données servent à améliorer les produits. À trancher avant d'envoyer du corpus.
- Vercel Hobby : usage réservé au non commercial. À confirmer avec Mathis.
- Le français de `paraphrase-multilingual-MiniLM-L12-v2` n'est pas confirmé. Sinon, passer à `multilingual-e5-large` (2,24 Go à télécharger dans Actions).
- Le poids de fastembed dans Actions est à mesurer (temps de téléchargement non mesuré).
