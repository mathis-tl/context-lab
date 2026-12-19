# ContextLab

Un agent RAG construit avec LangGraph, et un banc d'essai qui mesure **quelles parties du contexte de l'agent servent vraiment** à chaque étape. Le banc d'essai en déduit des politiques de contexte qui envoient moins de tokens, puis vérifie ce que cela coûte en qualité.

**Site (les résultats, écran par écran) : https://contextlab-sooty.vercel.app**

[![Écran 1 du site : le projet](docs/img/site-ecran-1.png)](https://contextlab-sooty.vercel.app)

## Le problème

À chaque étape, un agent qui répond à partir de documents reçoit un paquet de texte : consignes, extraits retrouvés dans une base, résultats d'outils, historique. C'est son contexte. Chaque token envoyé coûte de l'argent, et du texte hors sujet peut faire dérailler la réponse. La plupart des équipes règlent cela à l'intuition. Ici, on mesure.

## Ce qui a été fait

**1.** **Un agent RAG complet.** Corpus : les *Lois du Jeu IFAB 2026/27* (68 demi-pages, 59 chunks). Graphe LangGraph : planifier, récupérer 5 chunks, évaluer s'il en sait assez (2 tours au plus), répondre en citant ses sources. Modèle : `gemini-3.5-flash-lite`. Chaque appel est tracé dans Langfuse.

**2.** **Un jeu de 30 questions** qui demandent de croiser au moins deux passages du règlement, dont 15 avec un passage trompeur planté.

**3.** **Un banc d'essai par retrait.** Le contexte reçu est retiré chunk par chunk, la réponse est rejouée, et un juge LLM note la différence. 187 retraits mesurés : 20,3 % des tokens retirés étaient utiles, 77,0 % sans effet, 2,7 % gênants.

**4.** **Un juge calibré.** Sur 39 cas notés aussi à la main, le juge donne la même note que l'humain dans 94,9 % des cas (kappa : 0,809).

**5.** **Trois politiques de contexte comparées à l'agent de base** sur les mêmes 30 questions.

## Résultats

| Méthode | Tokens de prompt | Note moyenne du juge | Notes identiques à l'agent de base |
| --- | --- | --- | --- |
| Agent de base | référence | 0,700 | référence |
| Le tri | −14,0 % | 0,667 | 28 sur 30 |
| Le raccourci | −43,7 % | 0,667 | 25 sur 30 |
| Le raccourci prudent | −24,1 % | 0,700 | 28 sur 30 |

[![Écran 4 du site : tokens et qualité par méthode](docs/img/site-ecran-4.png)](https://contextlab-sooty.vercel.app)

**Limites, dites telles quelles :**

• 30 questions, un seul corpus, un seul petit modèle : ce sont des mesures, pas une loi générale.
• Deux exécutions complètes de l'agent de base diffèrent déjà sur 9 questions sur 30 : le bruit de mesure est du même ordre que l'écart entre méthodes. Chaque méthode change au plus 5 notes.
• Les économies portent sur les tokens de prompt, pas sur le temps de réponse.

Les 150 réponses notées (5 séries × 30 questions) sont toutes visibles dans la grille du site, avec le lien vers la trace Langfuse de chaque réponse.

[![Écran 6 du site : les preuves, question par question](docs/img/site-ecran-6.png)](https://contextlab-sooty.vercel.app)

## Contraintes de conception

• **Coût zéro** : offres gratuites d'API uniquement, aucun serveur loué, pas de LLM local.
• **Tout appel LLM tourne dans GitHub Actions**, en lots courts, avec un cache indexé par l'empreinte du prompt complet : relancer sans changement fait 0 appel. Les secrets restent dans GitHub Actions.
• **Le site est statique** (Astro) et lit un seul fichier, `data/site/results.json`, produit par `lab/build_results.py` : aucun appel API à l'exécution, aucun chiffre écrit en dur dans les pages.
• **Chaque affirmation est couverte par un test** : les tests du site vérifient par exemple que les graphes de l'agent affichés correspondent à `agent/graph.py`.

## Organisation du dépôt

| Dossier | Contenu |
| --- | --- |
| `rag/` | extraction du PDF, découpage en chunks, embeddings, base `sqlite-vec`, évaluation de la recherche |
| `agent/` | graphe LangGraph, appels au modèle, traces |
| `lab/` | banc d'essai : ablations, juge, calibration, politiques, export Langfuse, construction de `results.json` |
| `site/` | site Astro (7 écrans) |
| `tests/` | tests (agent, banc d'essai, site) |
| `docs/specs/` | une spécification vivante par brique (M1 à M6) |
| `.github/workflows/` | les exécutions qui appellent les API |

## Lancer en local

```bash
uv sync
uv run pytest            # tests du projet, sans appel réseau
cd site && npm ci && npm run dev   # le site, sur les résultats déjà produits
```

Les exécutions qui appellent un modèle ou un service d'embeddings passent par les workflows GitHub Actions : elles ont besoin de secrets qui ne sont pas dans le dépôt.

## Documentation

La présentation complète du projet est dans [`projet.md`](projet.md). Le détail de chaque brique est dans [`docs/specs/`](docs/specs/).
