# Context Lab : le cours complet du projet

*Document de cours écrit le 9 décembre 2026 et complété le 11 décembre 2026 avec la clôture du jalon M5. Il est destiné à être lu par NotebookLM pour produire des explications audio et vidéo de niveau ingénieur. Tous les chiffres viennent de mesures réelles du projet, sauf mention contraire.*

Ce document explique le projet Context Lab de bout en bout : le problème, les concepts, les technologies, chaque étape de construction, les résultats obtenus, ce qui a échoué et pourquoi. Il s'adresse à un ingénieur qui veut comprendre le fonctionnement interne, pas seulement le résumé. Chaque chapitre peut être lu seul. Le dernier chapitre donne des consignes prêtes à coller dans NotebookLM.

---

## Chapitre 1. Le problème et l'objectif

### 1.1 Le problème

Un agent IA qui répond à partir de documents envoie à un modèle de langage, à chaque étape de son raisonnement, un gros bloc de texte. Ce bloc contient des consignes, des extraits de documents retrouvés par une recherche, des résultats d'outils et l'historique des étapes précédentes. Ce bloc s'appelle le **contexte**.

Le contexte coûte cher. Chaque mot envoyé est facturé, ralentit la réponse, et du texte hors sujet peut faire dérailler le modèle. Pourtant, la plupart des équipes décident de ce qu'elles mettent dans le contexte à l'intuition : « on garde les 5 meilleurs extraits », « on garde tout l'historique ». Personne ne mesure ce qui sert vraiment.

### 1.2 L'idée du projet

Le projet a deux parties qui se répondent.

La première partie est un **agent RAG** construit avec LangGraph. Il répond à des questions sur un document réel, les Lois du Jeu du football publiées par l'IFAB, en cherchant lui-même les passages utiles.

La seconde partie est **Context Lab**, un banc d'essai. Il rejoue les étapes de l'agent en retirant ou en modifiant des parties du contexte, fait noter chaque réponse par un juge automatique, et en déduit quelles parties servent vraiment. L'objectif final est une **politique de contexte** : une règle qui décide ce qui entre dans le contexte, et qui garde la qualité des réponses avec moins de texte.

La phrase visée par le projet est : « À qualité égale, l'agent utilise X % de tokens en moins, et voici comment je l'ai prouvé. » Le mot important est « prouvé » : tout le projet est construit pour que ce chiffre soit vérifiable, reproductible et honnête, y compris quand le résultat est négatif.

### 1.3 Les contraintes qui façonnent tout le projet

Quatre contraintes expliquent la plupart des choix techniques.

**Coût zéro.** Le projet n'utilise que des offres gratuites d'API. Il n'y a aucun serveur loué. Une réserve de 5 dollars de crédit chez xAI existe mais n'a pas servi.

**Machine légère.** Le développeur travaille sur un MacBook Air M2 avec peu d'espace disque. Il n'y a donc aucun modèle d'IA local et pas de PyTorch. L'environnement Python local reste très léger.

**Tous les appels de modèles dans GitHub Actions.** Les appels aux modèles de langage et le calcul des embeddings tournent sur les machines gratuites de GitHub Actions, parce que le dépôt est public. En local, on ne fait que du développement, des tests rapides et des petites sondes de données.

**Pas de runs longs.** Chaque lancement s'arrête après environ 13 à 15 minutes ou après un nombre maximal d'appels. Un cache permet au lancement suivant de reprendre exactement où le précédent s'est arrêté, sans refaire les appels déjà faits.

---

## Chapitre 2. Les concepts clés, définis simplement

Ce chapitre définit tous les termes utilisés ensuite. Un ingénieur peut le lire comme un glossaire raisonné.

### 2.1 Modèles de langage et tokens

Un **modèle de langage**, ou LLM, est un programme qui reçoit du texte et produit du texte. Il ne lit pas des mots mais des **tokens**, des morceaux de mots. En français, un token fait en moyenne environ 4 caractères. Dans ce projet, on estime le nombre de tokens d'un texte en divisant son nombre de caractères par 4. Les fournisseurs facturent et limitent l'usage en tokens.

Le **prompt** est le texte complet envoyé au modèle pour un appel. Le **contexte** désigne le contenu de ce prompt à une étape donnée de l'agent.

La **température** règle le hasard de la réponse. À température 0, le modèle choisit toujours le token le plus probable. En théorie, la même entrée donne alors la même sortie. En pratique, ce n'est pas vrai chez les fournisseurs d'API : le projet a mesuré qu'avec le même prompt et une température de 0, la réponse n'était identique au caractère près que dans 5 cas sur 30. Ce phénomène s'appelle le **bruit**, et il est central dans la suite.

### 2.2 RAG, chunks et chunking

**RAG** signifie Retrieval-Augmented Generation : génération augmentée par la recherche. Au lieu de demander au modèle de répondre de mémoire, on cherche d'abord dans des documents les passages pertinents, on les met dans le prompt, et on demande au modèle de répondre à partir de ces passages, en citant ses sources.

Un **chunk** est un extrait de document découpé à l'avance pour la recherche. On ne peut pas chercher efficacement dans un document de 70 pages d'un seul bloc. On le découpe donc en extraits de taille raisonnable, et on cherche parmi ces extraits.

Le **chunking** est l'opération de découpage. Le projet compare deux familles de découpage :

Le **découpage à taille fixe** coupe le texte tous les N caractères, en reculant jusqu'à l'espace précédente pour ne jamais couper un mot. Il ajoute un **chevauchement** : chaque chunk reprend les 120 derniers caractères du précédent, pour qu'une phrase coupée à la frontière soit entière dans au moins un des deux chunks. Le projet teste trois tailles : 400, 800 et 1 600 caractères. Elles s'appellent `fixed-400`, `fixed-800` et `fixed-1600`.

Le **découpage par structure** suit les titres du document : un chunk commence à chaque titre de section, une section trop longue est recoupée aux sous-titres, une section trop courte est fusionnée avec la suivante. Cette variante s'appelle `structure`.

### 2.3 Embeddings et similarité

Un **embedding** est une liste de nombres, un vecteur, qui représente le sens d'un texte. Deux textes de sens proche ont des vecteurs proches, même s'ils n'emploient pas les mêmes mots. Le modèle d'embeddings retenu, `embeddinggemma-300m` de Google, produit des vecteurs de 768 nombres.

La **similarité cosinus** mesure la proximité de deux vecteurs. Elle vaut 1 si les vecteurs pointent dans la même direction, 0 s'ils n'ont rien en commun. Pour chercher les chunks pertinents pour une question, on calcule l'embedding de la question, puis sa similarité avec l'embedding de chaque chunk, et on garde les meilleurs.

Les modèles d'embeddings récents utilisent des **préfixes** : on ajoute « task: search result | query: » devant une question et « title: none | text: » devant un document. Le modèle sait ainsi quel rôle joue chaque texte, ce qui améliore la recherche.

Une **base vectorielle** stocke les vecteurs et retrouve rapidement les plus proches d'un vecteur donné. Le projet utilise `sqlite-vec`, une extension de SQLite qui tient dans un seul fichier, sans serveur.

### 2.4 Top-k et recall@k

**Top-k** signifie « les k meilleurs ». Une recherche top-5 renvoie les 5 chunks les plus similaires à la question. L'agent du projet récupère 5 chunks par recherche. Le terme revient en M5, où « politique top-3 » veut dire : ne garder dans le contexte que les 3 premiers chunks récupérés.

Le **recall@k**, ou rappel à k, mesure la qualité d'une recherche. Pour chaque question du jeu de test, on connaît à l'avance les passages nécessaires pour répondre. Le recall@5 est la part des questions dont tous les passages nécessaires figurent dans les 5 premiers chunks retrouvés. Un recall@5 de 0,875 sur 40 questions veut dire que 35 questions sur 40 ont tout ce qu'il faut dans le top-5.

Pour vérifier qu'un chunk contient bien un passage nécessaire, le projet utilise des **ancres** : pour chaque question, des phrases exactes du document, de 25 à 60 caractères, qui doivent apparaître dans le contexte. Une ancre trouvée dans un chunk prouve que le chunk contient l'information. Ce choix rend l'évaluation de la recherche indépendante des frontières de chunks.

### 2.5 Agents et LangGraph

Un **agent** est un programme où un modèle de langage enchaîne plusieurs étapes et décide lui-même quand chercher plus d'informations ou appeler un outil. Contrairement à un RAG simple, qui fait une recherche puis une réponse, un agent peut faire plusieurs recherches et ajuster sa stratégie.

**LangGraph** est un framework Python qui décrit un agent comme un **graphe** : des **nœuds**, qui sont des étapes, reliés par des transitions. Un **état partagé** circule entre les nœuds : la question, les chunks récupérés, l'historique, le nombre de tours. Certaines transitions sont conditionnelles : par exemple, après l'étape d'évaluation, on va soit vers la réponse, soit vers un outil, selon la décision du modèle.

Un **outil** est une action que l'agent peut déclencher, comme lancer une nouvelle recherche ou lire une page entière du document.

### 2.6 Traces et segments

Une **trace** est l'enregistrement complet d'un appel au modèle : le prompt exact envoyé, la réponse, les tokens consommés. Dans ce projet, chaque prompt est découpé en **segments typés** : consigne système, question, chunk, sortie d'outil, historique. Chaque segment a un identifiant, une source et une taille estimée en tokens. La concaténation des segments redonne le prompt exact, au caractère près. Ce format est ce qui permet ensuite de rejouer une étape en retirant un segment précis.

### 2.7 Juge LLM, calibration et kappa

Un **juge LLM** est un modèle de langage chargé de noter les réponses d'un autre. On lui donne la question, la réponse attendue et la réponse de l'agent, et il rend une note. Le projet utilise un barème à trois niveaux : `juste`, `partiel`, `faux`. Pour les calculs, on les convertit en rangs : faux vaut 0, partiel vaut 1, juste vaut 2.

Le juge doit être un modèle différent de l'agent, pour éviter qu'un modèle se note lui-même avec indulgence.

La **calibration** consiste à vérifier que le juge note comme un humain. Le développeur a noté lui-même des réponses à l'aveugle, sans voir les notes du juge, puis on a comparé.

L'**accord brut** est la part des réponses où humain et juge donnent la même note. Il est trompeur quand une note domine : si 90 % des réponses sont justes, un juge qui dit toujours « juste » obtient 90 % d'accord sans rien comprendre.

Le **kappa de Cohen** corrige ce biais. Il compare l'accord observé à l'accord qu'on obtiendrait par hasard avec les mêmes proportions de notes. Un kappa de 0 veut dire « pas mieux que le hasard », 1 veut dire « accord parfait ». Au-dessus de 0,8, on parle en général d'accord très fort.

### 2.8 Ablation, bruit et questions stables

Une **ablation** consiste à retirer un élément pour mesurer ce qu'il apportait. Le terme vient de la médecine et de la recherche en apprentissage automatique. Ici, on retire un chunk du contexte, on rejoue l'étape, on fait noter la nouvelle réponse, et on compare à la note d'origine.

Une **ablation hiérarchique** retire d'abord des groupes entiers, par exemple tous les chunks d'un coup, puis descend au niveau individuel. Elle économise des appels.

Le **bruit** est la variation de la réponse qui ne vient pas du changement de contexte, mais du hasard du modèle et du juge. Pour le mesurer, on rejoue exactement le même prompt deux fois. Si la note change alors qu'on n'a rien modifié, ce changement est du bruit. Une ablation n'est interprétable que si son effet dépasse le bruit.

Une **question stable** est une question dont la note reste identique quand on rejoue le même prompt : note d'origine, répétition 1 et répétition 2 toutes égales. Sur les questions instables, on ne peut rien conclure d'un changement de note.

### 2.9 Distracteurs

Un **distracteur** est un chunk plausible mais inutile, ajouté volontairement au contexte pour tester l'outil de mesure. S'il est bien conçu, le retirer ne doit pas faire baisser la note. Si le banc d'essai classait les distracteurs parmi les chunks utiles, il serait faux. Les distracteurs servent donc de contrôle de validité.

### 2.10 Cache, empreinte et reproductibilité

Une **empreinte**, ou hash, est un code court calculé à partir d'un contenu, par exemple avec SHA-256. Deux contenus identiques ont la même empreinte, deux contenus différents ont des empreintes différentes en pratique.

Le **cache** du projet stocke chaque réponse de modèle sous une clé égale à l'empreinte de quatre éléments : le fournisseur, le modèle, les paramètres et le prompt complet. Si on renvoie exactement le même prompt avec les mêmes réglages, la réponse est lue dans le cache au lieu de rappeler le modèle. Conséquence : relancer une expérience sans rien changer coûte 0 appel, ce qui permet de reprendre un lancement interrompu et de vérifier qu'un résultat est complet.

### 2.11 Quotas et erreurs d'API

Les offres gratuites limitent l'usage par **minute** (RPM, requêtes par minute) et par **jour** (RPD, requêtes par jour). Le modèle de l'agent est limité à 15 requêtes par minute et environ 500 par jour.

Les erreurs HTTP comptent beaucoup dans ce projet. Le code **429** veut dire « trop de requêtes ». Le code **503** veut dire « service surchargé » : chez Google, il arrive souvent aux heures de forte demande. Les codes 400, 401, 403 et 404 signalent une erreur de requête, de clé ou de modèle, qu'il ne sert à rien de réessayer. Le client du projet réessaie donc seulement sur 429, 5xx et coupure réseau, avec des attentes croissantes de 5, 10, 20 puis 40 secondes. Cette technique s'appelle le **backoff exponentiel**. Si le serveur envoie un en-tête `Retry-After`, le client respecte la durée demandée.

---

## Chapitre 3. La stack technique et pourquoi chaque choix

Chaque choix a été documenté avec ses sources et sa date de lecture, parce que les offres gratuites changent vite.

### 3.1 Le modèle de l'agent : Gemini 3.5 Flash Lite

L'agent utilise `gemini-3.5-flash-lite` de Google, en offre gratuite. Il est rapide, accepte un contexte très long et offre 15 requêtes par minute. Le choix initial était `gemini-3.1-flash-lite`, mais le 3 décembre ce modèle a répondu 503 à 20 appels sur 20 pendant une saturation chez Google, alors que le 3.5 répondait normalement. Le projet a donc basculé sur le 3.5 et garde le 3.1 comme repli. Changer de modèle tient en une ligne de configuration.

Groq était envisagé au départ, mais son API était inaccessible lors des tests. Il a été écarté.

### 3.2 Le juge : Gemma 4 26B A4B

Le juge est `gemma-4-26b-a4b-it`, un modèle ouvert de Google, servi gratuitement via la même API. C'est une autre famille que l'agent, ce qui respecte la règle « le juge n'est pas l'agent ». Son quota est séparé : 30 requêtes par minute et 14 400 par jour. Le projet le limite à 25 requêtes par minute.

Le premier candidat était Gemma 4 31B. Il a été écarté : il n'a noté que 12 réponses sur 40 en deux lancements, avec 86 % de tentatives en erreur 503, et sur une question il a épuisé toute sa réponse en raisonnement interne sans jamais produire la note. Le 26B A4B, avec le raisonnement interne réglé au minimum, a noté 39 réponses sur 40 en un seul lancement de 11 minutes, avec 100 % de réponses lisibles. « A4B » signifie qu'il n'active qu'environ 4 milliards de paramètres par token, ce qui le rend plus rapide.

D'autres juges gratuits ont été examinés et écartés : GitHub Models a été retiré en juillet 2026, Mistral gratuit n'inclut aucun usage d'API, OpenRouter gratuit est limité à 50 requêtes par jour.

### 3.3 Les embeddings : fastembed et embeddinggemma-300m

Les embeddings sont calculés par la bibliothèque `fastembed`, qui exécute les modèles au format ONNX, sans PyTorch. Elle tourne uniquement dans GitHub Actions. En local, les tests utilisent un faux modèle d'embeddings déterministe.

Le premier modèle essayé, `paraphrase-multilingual-MiniLM-L12-v2`, ne lit que les 128 premiers tokens d'un texte, soit environ 400 à 500 caractères de français. Le reste est ignoré sans avertissement. Avec des chunks de 1 600 caractères, 44 ancres sur 55 étaient invisibles pour la recherche. Une parade par fenêtres glissantes de 128 tokens a été construite, mais le recall@5 restait faible : entre 0,375 et 0,525. Le projet a donc adopté `google/embeddinggemma-300m`, qui lit jusqu'à 2 048 tokens. Il a obtenu un recall@5 entre 0,650 et 0,875 selon la variante de chunking, sans fenêtres.

Une recherche hybride, qui mélange la similarité des embeddings avec une recherche par mots-clés TF-IDF, a aussi été testée. Elle faisait moins bien que les embeddings seuls : 32 questions réussies sur 40 contre 35. Elle a été écartée.

**TF-IDF** est une méthode classique de recherche par mots : un mot pèse lourd s'il est fréquent dans le texte et rare dans l'ensemble des documents.

### 3.4 La base vectorielle : sqlite-vec

`sqlite-vec` tient dans un seul fichier et n'ajoute presque rien à l'environnement : 0,26 Mo. L'alternative LanceDB tirait des bibliothèques lourdes, pour un environnement de 317 Mo. Pour 59 chunks, une base légère suffit largement.

### 3.5 L'agent : LangGraph

LangGraph est imposé par l'objectif du projet : c'est une compétence recherchée. Il décrit l'agent comme un graphe d'étapes avec un état partagé, ce qui rend chaque étape traçable.

### 3.6 L'exécution : GitHub Actions

Tous les calculs coûteux tournent dans GitHub Actions, gratuit pour un dépôt public. Chaque expérience est un **workflow** déclenché à la main (`workflow_dispatch`), jamais automatiquement à chaque modification, pour ne jamais consommer de quota sans décision explicite. Les résultats sont publiés comme **artefacts**, des fichiers téléchargeables après le lancement, puis versionnés dans le dépôt.

Le cache de GitHub Actions conserve le fichier de cache des réponses entre deux lancements. Une subtilité a coûté des appels pendant le projet : un cache GitHub n'est visible que depuis sa propre branche et depuis la branche principale. Un cache créé sur une branche de travail n'est pas réutilisable depuis une autre branche de travail.

La clé API est un **secret GitHub**, jamais écrite dans le code, jamais affichée, et limitée à la seule étape qui en a besoin.

### 3.7 Le site : Astro sur Vercel

Le résultat final sera présenté par un site statique Astro hébergé gratuitement sur Vercel. Le site lit un fichier `results.json` et ne fait aucun appel d'API quand on le visite.

### 3.8 Les outils de développement

Python 3.12, `uv` pour gérer l'environnement, `pytest` pour les tests, `ruff` pour la qualité du code. Un script `.claude/check.sh` lance en moins de deux minutes le lint, les quelque 380 tests rapides et une vérification de la documentation des fonctions. Il doit être vert avant toute validation.

---

## Chapitre 4. M0 : fixer la stack et tester les quotas

### Ce qu'on fait

Avant d'écrire la moindre ligne de pipeline, on choisit chaque brique sur des sources officielles datées, puis on vérifie en conditions réelles que les quotas gratuits tiennent. Une sonde de quotas envoie 20 appels à chaque modèle, 15 espacés et 5 en rafale, et note les codes HTTP, les latences et les en-têtes de quota.

### Pourquoi

Les offres gratuites changent sans prévenir, et les documentations sont souvent incomplètes. Construire tout un pipeline sur un quota imaginaire serait une perte de temps.

### Ce qu'on a trouvé

Le modèle de l'agent a répondu 20 fois sur 20 avec une latence médiane d'une demi-seconde. Le premier juge, Gemma 31B, a échoué 10 fois sur 20 en 503, avec des latences jusqu'à 59 secondes. Aucune réponse ne contenait d'en-tête de quota : le suivi du quota doit donc être fait par le client lui-même, qui compte ses appels et respecte une pause de 4 secondes entre deux requêtes pour rester sous 15 par minute.

Leçon durable : un client qui ne réessaie que sur l'erreur 429 ne suffit pas. Il doit classer tous les codes d'erreur.

---

## Chapitre 5. M1 : le pipeline RAG

### 5.1 Le corpus

Le corpus est l'édition 2026-2027 des Lois du Jeu de l'IFAB, en français. On en garde deux zones : les Lois 11 à 17 (hors-jeu, fautes, coups francs, penalty, rentrée de touche, coup de pied de but, corner), soit les pages 117 à 161, et la section des modifications, pages 179 à 201. Le PDF est en pages doubles, ce qui donne 68 demi-pages et 1 425 lignes de texte.

Ce corpus a été choisi parce qu'il est précis, vérifiable et piégeux : beaucoup de règles se ressemblent, et les réponses demandent souvent de combiner deux passages.

### 5.2 L'extraction du PDF

Extraire proprement un PDF est plus difficile qu'il n'y paraît. Trois problèmes ont été résolus.

Les lignes de texte ont été regroupées par leur **ligne d'écriture** plutôt que par le haut des caractères, parce que la position du haut varie de 19,5 points entre la police normale et la police grasse. Sans ce choix, une même ligne était coupée en deux.

Les **passages barrés** de la section des modifications, qui montrent l'ancienne règle remplacée, sont détectés par un trait rouge sombre qui traverse les caractères. Ils sont marqués `~~texte~~`. Le texte montré à l'agent garde ces marques, pour qu'il sache qu'une règle a été remplacée. Le texte utilisé pour les embeddings supprime les passages barrés, pour ne pas mélanger ancienne et nouvelle règle dans le vecteur.

Une vérification de complétude compare le nombre de lettres du PDF et du corpus : l'écart maximal est de 0,09 %.

### 5.3 Les questions de test

Un premier jeu de 40 questions a été écrit, avec pour chacune la réponse attendue et 55 ancres au total. Ces questions sont de deux types : simples, avec un seul passage nécessaire, et multi-passages.

### 5.4 Le découpage et l'indexation

Les quatre variantes de chunking ont produit 620 chunks au total. La variante retenue pour l'agent, `fixed-1600`, en compte 59. Chaque chunk porte un identifiant comme `fixed-1600-0034`, ses pages de début et de fin et sa section. Les chunks ne chevauchent jamais les deux zones du document et ne coupent jamais un passage barré.

### 5.5 L'évaluation de la recherche

On mesure le recall@k pour k valant 1, 3, 5 et 10, avec un **intervalle de confiance par bootstrap**. Le bootstrap consiste à tirer au hasard 1 000 échantillons de questions avec remise et à recalculer le score sur chacun. La dispersion des scores donne une fourchette honnête. Avec seulement 40 questions, un écart de quelques points entre deux variantes peut être du hasard.

Résultats avec `embeddinggemma-300m`, recall@5 sur 40 questions : 0,650 pour `fixed-400`, 0,675 pour `fixed-800`, 0,875 pour `fixed-1600`, 0,725 pour `structure`. L'intervalle à 95 % de `fixed-1600` va de 0,750 à 0,975.

### Pourquoi les gros chunks gagnent ici

À nombre de chunks égal, un chunk de 1 600 caractères contient quatre fois plus de texte qu'un chunk de 400. Il a donc plus de chances de contenir l'ancre. Mais il envoie aussi plus de tokens. La comparaison juste se fait à quantité de texte égale, et c'est ce qu'a fait plus tard le jalon M5 : `fixed-800` avec 10 chunks donne exactement le même recall@5 que `fixed-1600` avec 5 chunks, pour le même nombre de tokens. La taille de chunk n'est donc pas un levier pour réduire le contexte.

---

## Chapitre 6. M2 : l'agent LangGraph

### 6.1 Le graphe

L'agent a quatre types d'étapes.

**Planifier** : le modèle lit la question et rédige une requête de recherche. Il répond en JSON, par exemple `{"requete": "..."}`.

**Récupérer** : sans modèle de langage, on calcule l'embedding de la requête et on récupère les 5 chunks les plus proches dans la base. Les chunks déjà présents ne sont pas dupliqués.

**Évaluer** : le modèle lit la question et tous les chunks récupérés, et décide si l'information suffit. Il répond `{"assez": true}` ou `{"assez": false, "action": "chercher"}` avec une nouvelle requête, ou `"lire_page"` avec un numéro de page.

**Outil** : si l'évaluation demande plus d'information, l'outil `chercher` lance une nouvelle recherche avec une nouvelle requête, et l'outil `lire_page` ajoute le texte complet d'une page. On revient ensuite à récupérer puis évaluer.

**Répondre** : le modèle rédige la réponse finale et cite les identifiants des chunks utilisés, en JSON : `{"reponse": "...", "sources": [...]}`.

L'agent fait au plus 2 tours de recherche. Après le 2e tour, il passe à la réponse quoi qu'il arrive.

### 6.2 Les garde-fous

Le modèle ne renvoie pas toujours un JSON valide. Un **analyseur tolérant** retire les balises de code autour du JSON, réessaie une fois en cas d'échec, puis applique un repli raisonnable : la question elle-même comme requête, ou « assez » pour l'évaluation, ou le texte brut comme réponse. Chaque repli est marqué dans la trace.

Les sources citées sont vérifiées : une source qui n'est pas dans le contexte est retirée et consignée. Cela empêche le modèle d'inventer des références.

Chaque appel est tracé, même s'il échoue ou vient du cache.

### 6.3 Les résultats

L'agent a répondu aux 40 questions dans GitHub Actions en deux lancements, le premier arrêté proprement à 13 minutes. Il a fait 139 appels réels et consommé 230 563 tokens en entrée. La relance de contrôle a fait 0 appel : toutes les réponses venaient du cache. Le prompt médian faisait 2 345 tokens.

### 6.4 Les codes de sortie

Le moteur utilise des codes de sortie précis. 0 : terminé. 2 : budget refusé avant tout appel, parce que le nombre d'appels prévu dépasse le plafond. 3 : arrêt propre partiel, à cause de l'échéance de temps, du plafond d'appels, ou parce que le serveur reste saturé après tous les réessais. Le code 3 laisse le workflow vert, et le lancement suivant reprend grâce au cache.

---

## Chapitre 7. M3 : les évaluations et le juge calibré

### 7.1 Pourquoi ce jalon est crucial

Sans juge fiable, tout gain annoncé plus tard est invérifiable. Si le juge note au hasard, on peut « prouver » n'importe quoi.

### 7.2 Le choix et le réglage du juge

Voir le chapitre 3.2. Le juge retenu, Gemma 26B A4B avec raisonnement minimal, utilise un prompt court figé, appelé `v0-min`.

### 7.3 La calibration sur 40 réponses

Le développeur a noté à l'aveugle les 40 réponses du jeu M2. Sur les 39 réponses notées par les deux, l'accord brut est de 0,949, soit 37 sur 39, et le kappa de Cohen de 0,809. Les deux désaccords vont dans le même sens : le juge a mis « partiel » là où l'humain avait mis « juste ».

### 7.4 Le jeu de 30 questions multi-étapes

Un second jeu de 30 questions plus difficiles a été construit. Chacune demande 2 ou 3 passages situés dans au moins deux zones différentes du document. Onze questions sont **enchaînées** : le premier passage qualifie la situation, par exemple « c'est une faute passible de coup franc direct », et le second passage, introuvable avec les seuls mots de la question, donne la conséquence. Les 19 autres sont **juxtaposées** : deux sous-questions indépendantes.

Sur les 15 questions de numéro pair, un **distracteur** est planté : un chunk choisi parce qu'il ressemble à la question par ses mots (score TF-IDF élevé), mais qui vient d'une zone du document sans rapport avec les ancres. Il est ajouté au contexte après la première recherche.

### 7.5 Le run de référence M3

L'agent a répondu aux 30 questions dans le run `47568637494`, avec 113 appels au modèle et 276 521 tokens de prompt. Le juge a noté les réponses : 18 justes, 7 partielles, 5 fausses. Une seconde calibration sur 10 cas douteux a donné un accord de 0,900 et un kappa de 0,808.

### 7.6 La décision

Sur 49 notes communes, il y a 3 désaccords, tous dans le sens « juge un cran plus sévère », jamais plus indulgent. Une sévérité constante ne biaise pas les comparaisons entre politiques, puisque toutes sont notées par le même juge. Elle sous-estime seulement légèrement les scores absolus, ce que le site devra mentionner. Le juge a été validé tel quel.

---

## Chapitre 8. M4 : les ablations

### 8.1 Le principe : rejouer un contexte figé

On ne relance pas l'agent entier, parce que ses choix changeraient d'un run à l'autre et brouilleraient la mesure. On **fige** à la place le prompt exact de l'étape étudiée, tel qu'il a été envoyé pendant le run M3, et on rejoue seulement cette étape avec des variantes du prompt.

Pour ne pas stocker des mégaoctets de texte, le contexte figé ne garde que les identifiants des chunks. Les chunks sont reconstruits depuis le corpus, puis l'empreinte SHA-256 du prompt reconstruit est comparée à celle du prompt d'origine. Les 30 prompts sont reconstruits à l'identique, au caractère près. Cette vérification garantit qu'on mesure bien le contexte réel de l'agent.

### 8.2 L'étape étudiée : répondre

M4 étudie l'étape `repondre`. Une sonde a montré que les chunks représentent 96 % des tokens de ce prompt, en moyenne 3 117 tokens, avec 8 chunks par question en médiane. C'est donc là qu'il y a le plus à gagner.

### 8.3 Les variantes

Pour chacune des 30 questions, on génère :

Deux **répétitions** du prompt complet, pour mesurer le bruit. Pour forcer deux vrais appels au lieu d'une lecture du cache, un paramètre `repetition` est ajouté à la clé de cache, sans être envoyé au modèle.

Deux **retraits de groupe** : sans aucun chunk, et sans l'historique.

Un **retrait chunk par chunk** : une variante par chunk du contexte.

Total : 345 variantes. Elles ont été générées en 347 appels sur trois lancements, puis toutes notées par le juge.

### 8.4 La lecture des résultats

Pour chaque variante, on calcule un **delta** : le rang de la note de la variante moins le rang de la note d'origine. Sur une question stable, un chunk est dit **utile** si son retrait fait baisser la note (delta négatif), **neutre** si rien ne change, **gênant** si la note monte.

Résultats : 25 questions stables sur 30. Les 5 instables sont écartées. Sur les 187 retraits de chunk de ces 25 questions :

38 chunks sont utiles, pour 15 141 tokens.

144 sont neutres, pour 57 461 tokens.

5 sont gênants, pour 2 049 tokens.

Autrement dit, 77 % des tokens de chunks semblent ne servir à rien quand on les retire un par un.

Les groupes confirment le rôle des chunks : retirer tous les chunks fait baisser 16 questions stables sur 25. Retirer l'historique n'en fait baisser qu'une.

Les distracteurs valident l'outil : sur 15, 12 sont neutres, 2 sont sur des questions instables, et un seul fait baisser la note.

Le bruit est estimé à environ 3,2 % de changements de note dus au hasard.

### 8.5 Le piège découvert : neutre seul ne veut pas dire inutile

Cinq questions stables n'ont aucun chunk utile pris un par un, et pourtant retirer tous leurs chunks fait baisser leur note. L'explication est la **redondance** : plusieurs chunks contiennent la même information. Quand on en retire un, un autre la fournit encore. Quand on les retire tous, l'information disparaît. C'est pour cela qu'on ne peut pas additionner les chunks neutres pour prédire le gain d'un élagage : chaque politique doit être rejouée et notée.

---

## Chapitre 9. M5 : les politiques de contexte

### 9.1 La méthode commune

Chaque politique est une règle qui choisit quels chunks garder. On l'applique aux mêmes contextes figés de M3, avec deux répétitions, et on fait noter les réponses par le juge. On compte, sur les 25 questions stables, combien de questions voient leur note baisser par rapport au run de référence, et on mesure les tokens gagnés.

Une règle commune à toutes les politiques : le distracteur planté est toujours gardé. Sinon, une politique paraîtrait meilleure simplement parce qu'elle retire gratuitement un chunk ajouté artificiellement.

### 9.2 Les politiques testées sur l'étape répondre

**Top-k** : garder les k premiers chunks dans l'ordre où la recherche les a ramenés. Top-3 garde les 3 premiers, top-5 les 5 premiers. C'est la politique la plus simple et la plus répandue. Une sonde préalable a montré sa faiblesse : 11 des 38 chunks utiles arrivent aux rangs 6 et plus, c'est-à-dire par la deuxième recherche de l'agent.

**Oracle** : ne garder que les chunks jugés utiles en M4. Ce n'est pas une vraie politique, parce qu'on ne sait quels chunks sont utiles qu'après coup. Elle sert de **borne** : c'est le meilleur gain imaginable avec cette information.

**Élagage par pertinence** : garder les chunks dont la similarité avec la question est proche de celle du meilleur chunk de la même question. Concrètement, on garde un chunk si son score de similarité est au plus 0,08 en dessous du meilleur (politique `pert-08`), ou au plus 0,05 en dessous (`pert-05`, plus agressive). Ce seuil est **relatif** : il s'adapte à chaque question, parce que les scores absolus varient beaucoup d'une question à l'autre.

### 9.3 La sonde de pertinence et l'AUC

Avant de tester l'élagage, une sonde a recalculé dans GitHub Actions les scores de similarité de 225 couples question-chunk, sans aucun appel de modèle de langage. Elle a d'abord rejoué la recherche de l'agent et retrouvé exactement l'ordre des chunks pour les 30 questions, ce qui prouve que les scores sont ceux que l'agent a vus.

Pour savoir si le score sépare les chunks utiles des neutres, on utilise l'**AUC**. C'est la probabilité qu'un chunk utile pris au hasard ait un meilleur score qu'un chunk neutre pris au hasard. 0,5 veut dire que le score ne sépare rien, 1 qu'il sépare parfaitement. Résultats : le rang de recherche obtient 0,585, la similarité brute avec la question 0,574, la similarité relative au meilleur chunk 0,637, et la meilleure similarité avec une des requêtes de l'agent 0,644. La séparation est faible : la similarité sémantique ne sait pas bien dire quel chunk servira à la réponse.

### 9.4 Les résultats sur l'étape répondre

La note moyenne va de 0 à 2. Les deux chiffres de baisses correspondent aux répétitions 1 et 2.

Contexte complet : 3 114 tokens de prompt en moyenne, 0 question en baisse, note moyenne 1,48.

pert-08 : 2 403 tokens (moins 23 %), 6 questions en baisse, note 1,24.

top-5 : 2 314 tokens (moins 26 %), 9 questions en baisse, note 1,08.

pert-05 : 1 796 tokens (moins 42 %), 9 questions en baisse, note 1,06.

top-3 : 1 530 tokens (moins 51 %), 11 à 12 questions en baisse, note 0,90.

Oracle : 939 tokens (moins 70 %), 6 à 8 questions en baisse, note 1,20.

### 9.5 Comment lire ces résultats

Les baisses ne sont pas du bruit. Pour top-5, 22 réponses avaient un prompt identique au complet, et aucune n'a baissé. Les 28 réponses à prompt réduit ont baissé 18 fois. Le bruit du juge, autour de 3 %, est très loin de ces chiffres.

La pertinence bat le rang : à taille presque égale, pert-08 fait 6 baisses contre 9 pour top-5.

Même l'oracle perd en qualité. Il baisse surtout quand il ne garde qu'un ou deux chunks sur six à dix. C'est la redondance du chapitre 8.5 : un chunk « neutre » seul n'est pas inutile, il double l'information d'un autre.

**Conclusion pour l'étape répondre : élaguer les chunks ne permet pas de dire « X % de tokens en moins à qualité égale ».** Le meilleur compromis mesuré est pert-08, avec 23 % de tokens en moins pour 6 questions stables sur 25 en baisse. C'est un résultat négatif, mais solide et publiable : il montre qu'une économie naïve de contexte a un coût de qualité réel.

### 9.6 La découverte : l'étape évaluer consomme la majorité des tokens

En additionnant les tokens réellement facturés dans les 113 appels du run M3, on obtient : l'étape `evaluer` consomme 170 665 tokens de prompt, soit 62 % du total, en 53 appels. L'étape `repondre`, étudiée jusque-là, n'en représente que 37 %. `planifier` pèse 1 %.

La raison : à chaque tour, `evaluer` reçoit tous les chunks récupérés, qui font 95 % de son prompt, pour ne rendre qu'une décision courte, « assez » ou « chercher encore ». Et il est appelé une à trois fois par question.

Deuxième découverte : après le 2e tour de recherche, l'agent appelle quand même `evaluer` une 3e fois, mais le graphe ignore sa réponse et passe directement à la réponse finale, puisque le nombre maximal de tours est atteint. Ces 3es appels représentent 6 appels sur 53 et 24 377 tokens, soit 8,8 % de tous les tokens de l'agent. Les supprimer donnerait des réponses strictement identiques. Cette suppression sera intégrée à la validation finale.

### 9.7 M5c : les politiques pour l'étape évaluer

Mesurer l'étape `evaluer` est plus simple et moins cher que mesurer `repondre`. On n'a pas besoin du juge : on compare seulement la décision, « assez » ou « chercher », entre le contexte complet et le contexte réduit. Si la décision reste la même, la politique n'a rien changé au comportement de l'agent à cette étape.

Les 53 contextes `evaluer` du run M3 ont été figés et reconstruits à l'identique. Les 6 de rang 3, ignorés par le graphe, sont exclus : il en reste 47. Quatre variantes sont testées, chacune répétée deux fois :

`ev-complet` : le contexte complet rejoué, pour mesurer le bruit de la décision. 2 805 tokens en moyenne.

`ev-top3` : les 3 premiers chunks, plus le distracteur. 1 532 tokens, 52 % des tokens de chunks.

`ev-pert08` : l'élagage par pertinence, le meilleur de l'étape répondre. 2 264 tokens, 80 % des tokens de chunks. 17 contextes sur 47 restent identiques au complet.

`ev-tronc400` : tous les chunks gardés, mais chacun coupé à ses 400 premiers caractères. 868 tokens, 28 % des tokens de chunks. L'idée est nouvelle : pour décider s'il faut chercher encore, voir le début de chaque chunk suffit peut-être, alors que pour rédiger la réponse il faut le texte entier.

Le rapport distingue deux erreurs de décision qui n'ont pas le même coût. « Assez au lieu de chercher » fait perdre une recherche, donc risque de dégrader la réponse. « Chercher au lieu de assez » ajoute un tour de recherche, donc des tokens, sans risque pour la qualité.

Coût : 342 appels réels au modèle de l'agent, sans juge, répartis sur cinq lancements GitHub Actions, puis une relance de contrôle à 0 appel.

**Résultats sur les 47 décisions, deux répétitions :**

`ev-complet` : 47 décisions sur 47 identiques à M3, dans les deux répétitions. La décision « assez ou chercher » est donc sans bruit sur un contexte figé, ce qui rend toute bascule attribuable à la politique.

`ev-pert08` : 41 puis 40 décisions sur 47 identiques. Toutes les bascules sont des « chercher au lieu de assez », jamais l'inverse. Surtout, au **1er appel** `evaluer` de chaque question, les 30 décisions sur 30 sont identiques, dans les deux répétitions. Les bascules arrivent toutes au 2e appel.

`ev-top3` : 32 puis 34 sur 47, avec 14 « chercher au lieu de assez » et 1 « assez au lieu de chercher ».

`ev-tronc400` : 24 puis 23 sur 47. Couper chaque chunk à 400 caractères fait basculer l'agent vers « chercher » une fois sur deux : il voit trop peu pour se décider.

Sur 282 décisions réduites au total, une seule est une bascule risquée, « assez au lieu de chercher ». Un contexte réduit rend l'agent plus prudent, pas plus imprudent.

**Décision du 9 décembre :** la politique finale, appelée `evaluer-m5`, combine deux règles. **R1** : ne plus faire le 3e appel `evaluer`, ignoré par le graphe. **R2** : appliquer pert-08 au 1er appel `evaluer` seulement, là où il ne change aucune décision. Le 2e appel `evaluer` et l'étape `repondre` voient toujours tous les chunks. Gain attendu : environ 12 % des tokens de l'agent.

### 9.8 La validation finale sur l'agent réel

M5c travaillait sur des contextes figés. La vraie preuve exige de faire tourner l'agent complet avec la politique, puis de faire noter ses réponses par le juge.

**L'implémentation.** L'agent reçoit une option `politique`, qui vaut `aucune` par défaut. Avec `evaluer-m5`, deux changements. Après une recherche, si le nombre maximal de tours est atteint, le graphe va directement à la réponse, sans passer par `evaluer` (R1). Au 1er appel `evaluer`, l'agent calcule la similarité entre la question et chaque chunk avec le même modèle d'embeddings que la recherche, et ne montre au modèle que le distracteur et les chunks à moins de 0,08 du meilleur (R2). La liste des chunks de l'agent n'est pas modifiée : l'étape suivante voit tout. Deux vérifications précèdent tout appel payant. En local, l'agent factice produit avec `aucune` exactement les mêmes 121 prompts qu'avant la modification. Dans GitHub Actions, avec le vrai modèle d'embeddings, les scores calculés par l'agent égalent ceux de la sonde M5b1 à un millionième près, et le filtre retrouve exactement les chunks gardés par pert-08 sur les 30 contextes.

**Premier essai, et son piège.** Le run `evaluer-m5` a répondu aux 30 questions en 112 appels, avec 15,1 % de tokens de prompt en moins que le run M3. Le juge a donné 25 notes identiques sur 30 et 4 baisses. Mais la comparaison était faussée : l'agent repartait de zéro, et la requête rédigée par `planifier` différait de M3 pour 23 questions sur 30. C'est le bruit de répétition mesuré en M4 : même prompt, température 0, mais texte différent. Avec une autre requête, l'agent récupère d'autres chunks. On ne pouvait pas séparer l'effet de la politique de ce bruit.

**La solution : une comparaison appariée.** On a relancé l'agent avec `politique=aucune`. Le cache, indexé par l'empreinte du prompt, a resservi les réponses déjà obtenues dans le run `evaluer-m5` partout où le prompt était identique. Les 30 appels `planifier` ont donc rendu exactement la même requête, et l'agent est parti des mêmes chunks. La seule différence de départ est la politique. Bonus : 69 appels sur 113 sont venus du cache, et 20 des 30 notes du juge aussi.

**Résultats appariés, sur 30 questions multi-étapes :**

Tokens de prompt : 272 813 sans politique, 234 699 avec `evaluer-m5`, soit **14,0 % de moins**. L'étape `evaluer` passe de 53 à 48 appels et de 168 850 à 131 219 tokens, soit 22 % de moins. `planifier` et `repondre` restent stables.

Décision du 1er `evaluer` : 27 identiques sur 30. Deux questions, `m06` et `m13`, relancent une recherche avec le contexte filtré. Une seule, `m25`, s'arrête avec le contexte filtré alors qu'elle cherchait encore sans politique : c'est la bascule risquée, celle que M5c avait vue une fois sur 282.

Réponses finales : 20 sur 30 sont mot pour mot identiques. Leurs 20 notes sont donc identiques.

Notes du juge : sans politique, 17 `juste`, 8 `partiel`, 5 `faux`, note moyenne 1,40 sur 2. Avec `evaluer-m5`, 17 `juste`, 6 `partiel`, 7 `faux`, note moyenne 1,33. **28 notes sur 30 sont identiques, 2 baissent, aucune ne monte.**

Les deux baisses passent de `partiel` à `faux`. `m25` est la bascule risquée : sans les chunks filtrés, l'agent a cru en savoir assez, n'a pas cherché, et les passages nécessaires à la réponse n'étaient pas dans son contexte. C'est un vrai coût de la politique. `m13` fait partie des 5 questions instables de M4, dont la note change même sans retirer de chunk. Son changement passe aussi par une recherche supplémentaire, pas par une information perdue. Elle est probablement du bruit, sans qu'on puisse le prouver sur un seul run.

### 9.9 M5e : fusionner évaluer et répondre

**L'idée : éviter la double lecture du même contexte.** Après une recherche, l'agent lit tous ses chunks dans l'étape `evaluer` pour décider s'il en sait assez. Quand il répond « assez », l'étape suivante `repondre` relit exactement les mêmes chunks pour rédiger la réponse. Dans la référence sans politique, cette double lecture se produit sur les 30 questions sur 30. En demandant à `evaluer` de rédiger directement la réponse dès qu'il juge le contexte suffisant, on économise un appel complet de rédaction sur le même contexte. Une sonde sur les traces de référence estimait ce gain à **−37,6 %** des tokens de prompt.

**Le run `fusion` (−43,7 % de tokens, 4 baisses).** Sur 30 questions multi-étapes (run `49625494974` contre la référence appariée `49628970257`), `fusion` passe de 274 025 à 154 202 tokens de prompt (**−43,7 %**). Le juge donne 25 notes identiques sur 30, 4 baisses (`m16`, `m19`, `m20` passent de `juste` à `partiel` ; `m25` passe de `partiel` à `faux`) et 1 hausse (`m07` : `faux` → `juste`), soit une note moyenne de 1,333 contre 1,400. L'analyse des traces montre pourquoi 3 questions perdent un point : en fusionnant dès le 1er `evaluer`, 3 questions (`m16`, `m19`, `m20`) basculent de `chercher` à `assez` dès le 1er appel et s'arrêtent trop tôt, avant d'avoir trouvé tous les passages utiles.

**La variante `fusion-2` (−24,1 % de tokens, qualité conservée).** Pour éviter cet arrêt trop précoce, `fusion-2` garde le 1er appel `evaluer` strictement identique à la référence et n'active la fusion qu'au 2e `evaluer`. Sur les mêmes 30 questions (run `49840083262` contre `49628970257`), `fusion-2` passe de 274 025 à 208 083 tokens de prompt (**−24,1 %**). Le juge donne **28 notes identiques sur 30**, 1 baisse (`m25` : `partiel` → `faux`) et 1 hausse (`m07` : `faux` → `partiel`), avec une note moyenne inchangée à **1,400** (16 `juste`, 10 `partiel`, 4 `faux` dans les deux cas).

**Tableau comparatif des 3 résultats appariés :**

```
politique    mécanisme                                         tokens de prompt   notes identiques   baisses / hausses   note moyenne (référence)
evaluer-m5   pert-08 au 1er evaluer + suppression du 3e evaluer     −14,0 %          28 / 30              2 / 0              1,333 (1,400)
fusion       evaluer rédige la réponse dès qu'il dit « assez »      −43,7 %          25 / 30              4 / 1              1,333 (1,400)
fusion-2     idem, mais seulement au 2e evaluer                     −24,1 %          28 / 30              1 / 1              1,400 (1,400)
```

### 9.10 Les pistes écartées en M5 et pourquoi

**Réordonner les chunks** : 0 token gagné, seule la qualité peut bouger. Hors du but principal.

**Compresser l'historique ou mémoire glissante** : l'historique pèse au plus 4 % du prompt de répondre, et le retirer ne change rien sur 24 questions stables sur 25.

**Résumer les chunks avec un modèle** : coûterait des appels en plus, ce qui va contre l'objectif.

**Changer la taille des chunks** : même recall pour les mêmes tokens, comme expliqué au chapitre 5.

---

## Chapitre 10. Conclusion : ce que le projet a prouvé

### 10.1 La phrase-résultat

**Sur 30 questions multi-étapes, le projet établit trois compromis mesurés en comparaison appariée :**

```
politique    mécanisme                                         tokens de prompt   notes identiques   baisses / hausses   note moyenne (référence)
evaluer-m5   pert-08 au 1er evaluer + suppression du 3e evaluer     −14,0 %          28 / 30              2 / 0              1,333 (1,400)
fusion       evaluer rédige la réponse dès qu'il dit « assez »      −43,7 %          25 / 30              4 / 1              1,333 (1,400)
fusion-2     idem, mais seulement au 2e evaluer                     −24,1 %          28 / 30              1 / 1              1,400 (1,400)
```

Le projet visait « à qualité égale, X % de tokens en moins ». La réponse honnête tient en trois points sur la courbe : `fusion-2` réduit les tokens de **24,1 %** à qualité moyenne égale (**1,400**, 28 notes sur 30 identiques) ; `evaluer-m5` réduit de **14,0 %** (28/30 identiques, 2 baisses) ; `fusion` pousse l'économie à **43,7 %** au prix de 4 baisses (dont 3 arrêts trop précoces au 1er `evaluer`). Chaque mesure est appariée grâce au cache : mêmes requêtes `planifier`, mêmes chunks de départ, seule la politique change.

### 10.2 Ce qui a marché

**Mesurer où partent les tokens avant d'optimiser.** Les jalons M4 et M5a-b visaient l'étape `repondre`, la plus évidente. Mais `evaluer` consommait 62 % des tokens, pour ne rendre qu'une décision courte. Le gain est venu de là.

**Choisir la bonne mesure de qualité selon l'étape.** Pour `evaluer`, il suffit de comparer la décision, sans juge. C'est moins cher et sans bruit : 47 décisions sur 47 identiques en rejouant le contexte complet.

**Supprimer le travail inutile avant de compresser.** Le 3e appel `evaluer`, ignoré par le graphe, représentait 8,8 % des tokens. Le retirer ne change aucune réponse.

**Supprimer la double lecture du même contexte.** Quand `evaluer` répond « assez », `repondre` relisait exactement les mêmes chunks. Fusionner les deux au 2e `evaluer` (`fusion-2`) supprime cette double lecture sans perdre de qualité moyenne (28/30 notes identiques, −24,1 % de tokens).

**Apparier les comparaisons grâce au cache.** Le cache servait à reprendre les runs interrompus. Il a aussi permis de supprimer le bruit de `planifier` et de rendre la comparaison finale propre, pour un coût réduit.

### 10.3 Ce qui n'a pas marché

**Élaguer les chunks de l'étape répondre.** Aucune politique ne garde la qualité : le meilleur compromis, pert-08, coûte 6 questions stables sur 25 en baisse pour 23 % de tokens en moins. Même l'oracle perd en qualité, à cause de la redondance des chunks.

**La similarité sémantique comme mesure d'utilité.** Avec une AUC de 0,57 à 0,64, elle sépare mal les chunks utiles des neutres. Elle suffit pour la décision « assez ou chercher », pas pour choisir ce qui servira à la réponse.

### 10.4 Les limites

L'échantillon est petit : 30 questions, un seul run apparié par politique. Sur 30 questions, une baisse pèse déjà 3,3 %. La question `m25` baisse dans les 3 politiques (`evaluer-m5`, `fusion` et `fusion-2`) : c'est la question la plus fragile du jeu.

Le juge est un modèle, calibré sur 49 notes humaines avec un kappa d'environ 0,8, donc bon mais pas parfait. Le bruit de répétition de l'agent et du juge est réel : 5 questions sur 30 ont une note instable.

Les chiffres valent pour ce document, les Lois du Jeu de l'IFAB, pour ce modèle d'agent et pour des chunks de 1 600 caractères. Sur un autre corpus, la part de l'étape `evaluer` et la redondance des chunks peuvent être très différentes.

### 10.5 Ce qu'un ingénieur peut retenir

Avant d'optimiser un contexte, mesurer quelle étape consomme les tokens et quelle décision elle produit. Une étape de contrôle qui ne rend qu'un choix court supporte souvent un contexte réduit ; une étape de rédaction, beaucoup moins. Et un gain ne vaut que comparé au bruit, dans une comparaison appariée.

---

## Chapitre 11. M6 : le site

Le site final est un débogueur de contexte statique. En haut, il affiche les chiffres clés : le gain final, l'accord du juge et le taux de validation des distracteurs. Au centre, il rejoue une trace de l'agent étape par étape, avec le contexte de chaque étape coloré selon ce qui a réellement servi. En bas, il montre la courbe qualité-tokens de toutes les politiques et une section méthode et limites. Il est construit avec Astro, hébergé sur Vercel, et ne lit qu'un fichier `results.json`, sans aucun appel d'API.

---

## Chapitre 12. Les leçons de méthode

### 12.1 Mesurer avant de construire

Le projet sépare strictement la **sonde** et l'**implémentation**. Toute hypothèse sur les données, le PDF ou une API est d'abord vérifiée par un petit script en lecture seule. Un ticket de travail ne peut reposer que sur des hypothèses mesurées, avec le chiffre cité, ou couvertes par un test qui échoue si l'hypothèse est fausse. Cette règle est née d'une erreur réelle : une mesure d'embeddings a dû être invalidée parce que des fenêtres étaient découpées par mots au lieu de tokens, ce qui tronquait silencieusement le texte.

### 12.2 Le bruit d'abord

Tout effet mesuré est comparé au bruit. Les répétitions coûtent des appels, mais sans elles on prendrait le hasard pour un résultat.

### 12.3 Reproductibilité

Contextes figés vérifiés par empreinte, cache indexé par empreinte, relance de contrôle à 0 appel après chaque expérience, données versionnées dans le dépôt : n'importe qui peut vérifier chaque chiffre.

### 12.4 Honnêteté des résultats

Les résultats négatifs sont gardés et documentés. Le fichier `docs/PISTES_ABANDONNEES.md` liste chaque piste écartée avec sa raison chiffrée, pour ne jamais retester une idée déjà réfutée.

### 12.5 L'organisation du travail

Le développeur est l'unique architecte : rien n'est codé, aucun ticket n'est lancé, aucun appel d'API n'est fait sans son accord explicite. Une session d'architecture, Claude Opus, fait les sondes, écrit des tickets précis et relit le code. Un exécutant séparé, Gemini 4 via la ligne de commande Antigravity, implémente chaque ticket en écrivant les tests d'abord. L'architecte ne croit jamais le compte-rendu sur parole : il relit le diff et relance les tests. Les fichiers sensibles, comme les workflows GitHub Actions, sont montrés au développeur avant tout envoi.

### 12.6 Les quotas et la saturation

La saturation des serveurs gratuits a été le principal frein. Le juge Gemma a parfois répondu 503 à plus de 80 % des tentatives, et il a fallu dix lancements pour noter 180 réponses. Le système l'a absorbé grâce à trois mécanismes : les réessais avec backoff, l'arrêt propre en code 3 qui garde tout ce qui est fait, et la reprise gratuite par le cache.

### 12.7 Apparier avant de comparer

Comparer un run réel à un ancien run mélange l'effet testé et le bruit. Ici, la requête rédigée par l'agent changeait pour 23 questions sur 30 entre deux lancements identiques. On a donc rejoué la référence en réutilisant le cache, pour que tout ce qui ne dépend pas de la politique reste strictement identique. Une comparaison floue devient alors une mesure attribuable, et pour moins d'appels.

---

## Chapitre 13. Chronologie résumée

Le 26 novembre : présentation du projet. Du 27 au 28 novembre : M0, choix de la stack et sonde des quotas. Du 29 novembre au 2 décembre : M1, extraction du PDF, questions, chunking, choix du modèle d'embeddings. Du 3 au 4 décembre : M2, l'agent, 40 questions sur 40. Le 5 décembre : M3, choix et calibration du juge, 30 questions multi-étapes. Du 5 au 7 décembre : M4, 345 variantes d'ablation notées. Du 7 au 9 décembre : M5, politiques top-k, oracle, pertinence, puis découverte du poids de l'étape évaluer et mesure des 4 politiques M5c. Du 9 au 11 décembre : validation finale, avec l'implémentation de `evaluer-m5` dans l'agent, le run réel, le run de référence apparié et les notes du juge : 14 % de tokens en moins, 28 notes sur 30 identiques. Du 15 au 16 décembre : M5e, politiques `fusion` (−43,7 % de tokens, 25/30 notes identiques, 4 baisses) et `fusion-2` (−24,1 % de tokens, 28/30 identiques, moyenne 1,400 conservée) mesurées en comparaison appariée, clôturant M5 sur 3 résultats à égalité.

---

## Chapitre 14. Consignes à coller dans NotebookLM

Ces consignes servent à personnaliser les vidéos ou les résumés audio. Une vidéo par chapitre donne un meilleur résultat qu'une seule vidéo sur tout le document.

**Consigne générale, à ajouter à chaque fois :** « Public : ingénieur logiciel qui veut comprendre le fonctionnement interne. Ne simplifie pas à l'excès. Pour chaque étape, explique ce qu'on fait, comment ça marche techniquement, pourquoi on le fait et ce qu'on a mesuré, avec les chiffres exacts du document. Définis chaque terme technique la première fois. Garde les nuances : un résultat négatif est un résultat, pas un échec. Ne présente jamais une estimation comme une mesure. »

**Vidéo 1, les fondations (chapitres 1 à 3) :** « Explique le problème du coût du contexte des agents IA, l'objectif du projet, les contraintes de coût zéro, puis tous les concepts clés et la justification de chaque technologie, y compris les candidats écartés et pourquoi. »

**Vidéo 2, le pipeline RAG (chapitres 4 et 5) :** « Explique la sonde de quotas, puis la construction du pipeline RAG : extraction du PDF et ses pièges, chunking à taille fixe et par structure, embeddings et préfixes, base vectorielle, recall@k avec ancres et bootstrap, et pourquoi la taille de chunk n'est pas un levier à tokens égaux. »

**Vidéo 3, l'agent (chapitre 6) :** « Explique le graphe LangGraph de l'agent étape par étape, le rôle de chaque nœud, les outils, l'analyse JSON tolérante, la vérification des sources, les traces par segments, le cache et les codes de sortie. »

**Vidéo 4, le juge et les évaluations (chapitre 7) :** « Explique pourquoi un juge LLM doit être calibré, comment le juge a été choisi, ce que mesurent l'accord brut et le kappa de Cohen, comment le jeu de 30 questions multi-étapes et les distracteurs ont été construits, et pourquoi une sévérité constante du juge ne biaise pas les comparaisons. »

**Vidéo 5, les ablations (chapitre 8) :** « Explique la méthode des contextes figés vérifiés par empreinte, l'ablation hiérarchique, la mesure du bruit par répétitions, la notion de question stable, la classification utile, neutre, gênant, la validation par distracteurs, et le piège de la redondance. »

**Vidéo 6, l'optimisation (chapitre 9) :** « Explique chaque politique de contexte, top-k, oracle et élagage par pertinence avec seuil relatif, la sonde de pertinence et l'AUC, les résultats chiffrés et pourquoi aucune politique ne garde la qualité sur l'étape répondre. Puis explique la découverte du poids de l'étape évaluer, le 3e appel inutile, les quatre variantes de M5c et pourquoi on mesure l'accord des décisions sans juge. Termine par la validation finale : l'implémentation de evaluer-m5, le piège du premier run non apparié, le run de référence apparié grâce au cache, et les résultats exacts. »

**Vidéo 7, la conclusion (chapitre 10) :** « Explique la phrase-résultat du projet avec ses chiffres exacts et ses limites, ce qui a marché, ce qui n'a pas marché, et ce qu'un ingénieur peut en retenir pour ses propres agents. Ne présente pas le résultat comme plus fort qu'il n'est : 28 notes sur 30 identiques, 2 baisses, dont une clairement causée par la politique. »

**Vidéo 8, méthode et leçons (chapitres 11 et 12) :** « Explique le site final, puis les leçons de méthode : sonde avant implémentation, bruit d'abord, reproductibilité, honnêteté des résultats négatifs, organisation architecte et exécutant, gestion de la saturation des API gratuites, et comparaison appariée grâce au cache. »
