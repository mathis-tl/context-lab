# Context Lab — présentation du projet

*Version 2 · 26 novembre 2026 · Mathis*

> Schémas en Mermaid : GitHub les affiche directement. Dans VS Code, installe l'extension « Markdown Preview Mermaid Support » puis ouvre l'aperçu avec `Ctrl+Shift+V` (`Cmd+Shift+V` sur Mac).

---

# Partie 1 — Le projet simplement

## Le problème

Un agent IA qui répond à partir de documents reçoit à chaque étape un paquet de texte : consignes, extraits retrouvés dans une base, résultats d'outils, mémoire, historique de la conversation. C'est son **contexte**, et il grossit à chaque étape.

Personne ne sait vraiment quelle partie de ce contexte sert. Or chaque token envoyé coûte de l'argent, ralentit la réponse, et du texte hors sujet peut faire dérailler l'agent. Aujourd'hui, la plupart des équipes règlent ça à l'intuition.

## L'idée

Le projet a deux parties qui se répondent :

1. **Un agent LangGraph avec un vrai pipeline RAG** : découpage des documents (chunking), embeddings, base vectorielle, outils, mémoire.
2. **Context Lab, un banc d'essai qui mesure puis optimise le contexte de cet agent.** Il retire, réordonne ou compresse des morceaux du contexte, évalue la réponse, et en déduit une **politique de contexte** qui garde la qualité avec moins de tokens.

Le résultat attendu tient en une phrase : **« À qualité égale, mon agent utilise X % de tokens en moins, et voici comment je l'ai prouvé. »**

## Le parcours de bout en bout

```mermaid
flowchart TB
    subgraph IDX["1. Indexation"]
        C["Corpus de documents"] --> CH["Chunking<br/>2 stratégies comparées"]
        CH --> EM["Embeddings<br/>API gratuite"]
        EM --> VS["Base vectorielle<br/>fichier local"]
    end

    subgraph AG["2. Agent LangGraph"]
        Q["Question"] --> PL["Planifier"]
        PL --> RT["Récupérer des chunks"]
        RT --> TL["Appeler un outil"]
        TL --> AN["Répondre"]
    end

    subgraph CL["3. Context Lab"]
        TR["Traces : le contexte<br/>de chaque étape"] --> AB["Ablations hiérarchiques<br/>retirer, réordonner, compresser"]
        AB --> EV["Évals<br/>exact match + juge LLM calibré"]
        EV --> PO["Politique de contexte<br/>optimisée"]
    end

    VS --> RT
    AN --> TR
    PO -. "appliquée à l'agent" .-> AG
    PO --> RS["results.json"] --> SITE["4. Site : débogueur de contexte<br/>Vercel"]
```

Tout ce qui appelle un LLM tourne dans **GitHub Actions**, en lots courts. Le développement se fait dans **VS Code** avec Claude Code. Le site affiche les résultats sans aucun serveur.

## Ce que le projet prouve (profil AI engineer)

| Compétence | Où elle se voit |
| --- | --- |
| RAG | Pipeline complet, du document brut à la réponse sourcée |
| Chunking | Deux stratégies comparées sur la qualité du retrieval (recall@k) |
| Embeddings et base vectorielle | Indexation, recherche, choix argumenté du modèle et du stockage |
| Agents (LangGraph) | Graphe d'états avec outils et mémoire, traces à chaque étape |
| Évaluation | Jeu de test versionné, juge LLM dont l'accord avec un humain est mesuré |
| Context engineering | Mesure de ce qui sert, puis politique d'optimisation chiffrée |
| Mise en production à coût nul | API gratuites, cache, quotas respectés, exécution dans GitHub Actions |

**La phrase d'entretien :** « J'ai construit un agent RAG avec LangGraph, puis un banc d'essai qui mesure ce qui sert dans son contexte. J'en ai tiré une politique qui réduit les tokens de X % sans perte de qualité, validée par un juge LLM calibré sur mes propres annotations. »

## Gratuit, léger et sans runs longs

| Contrainte | Comment on la respecte |
| --- | --- |
| Gratuit | API LLM et embeddings en offre gratuite, GitHub Actions gratuit en dépôt public, Vercel Hobby pour le site |
| Mac M2 Air avec peu de disque | Aucun modèle local, pas de PyTorch. Seuls un environnement Python léger et une base vectorielle de quelques Mo sont installés |
| Pas de runs de plusieurs heures | Chaque lancement traite au plus environ 15 minutes de travail puis s'arrête. Le cache permet au lancement suivant de reprendre où on en était |
| Quotas gratuits limités | Budget calculé avant chaque lancement, ablations hiérarchiques pour économiser les appels, deux fournisseurs en parallèle |

**Ordres de grandeur (estimations, à vérifier au jalon M0) :** une expérience complète demande environ 300 appels, soit 3 ou 4 lots de 10 à 15 minutes. La construction prend environ 2 à 3 semaines en soirées jusqu'au premier résultat montrable, plus une semaine pour le site.

**La stack exacte n'est pas encore fixée.** Les quotas gratuits et les outils changent vite, donc le jalon M0 est une recherche documentée qui fixe chaque choix avec ses sources.

---

# Partie 2 — Les étapes en détail

## Vue d'ensemble

```mermaid
flowchart LR
    M0["M0 Stack et quotas<br/>recherche + test 5 min"]
    M1["M1 RAG<br/>chunking, embeddings,<br/>base vectorielle"]
    M2["M2 Agent<br/>LangGraph + traces"]
    M3["M3 Évals<br/>30 questions,<br/>juge calibré"]
    G1{{"Juge fiable ?"}}
    M4["M4 Context Lab<br/>ablations en lots<br/>dans Actions"]
    M5["M5 Optimisation<br/>politique de contexte,<br/>gain chiffré"]
    M6["M6 Site<br/>débogueur de contexte"]

    M0 --> M1 --> M2 --> M3 --> G1 --> M4 --> M5 --> M6

    subgraph OPT["Options"]
        M7["CrewAI : même tâche,<br/>autre framework"]
        M8["Réplication sur<br/>d'autres modèles"]
    end
    M6 -.-> OPT

    style M3 stroke-width:3px
    style M5 stroke-width:3px
```

Chaque jalon se termine par ta relecture. Les deux jalons en gras portent la crédibilité du projet : M3 (est-ce qu'on peut faire confiance aux évals ?) et M5 (le gain chiffré).

## M0 — Fixer la stack et tester les quotas

**Objectif :** choisir chaque brique sur des sources à jour, puis vérifier en 5 minutes que les quotas gratuits suffisent.

**Les choix à faire, avec les candidats de départ :**

| Brique | Candidats à comparer | Critères |
| --- | --- | --- |
| LLM de l'agent | Groq, Gemini (offres gratuites) | Quotas par minute et par jour, qualité, stabilité de l'offre |
| LLM juge | Un modèle différent de celui de l'agent | Éviter qu'un modèle se juge lui-même |
| Embeddings | Gemini Embedding (API), `fastembed` (ONNX, sans PyTorch) | Gratuité, qualité en français, poids sur le disque |
| Base vectorielle | LanceDB, sqlite-vec | Un seul fichier, aucun serveur, simple dans Actions |
| Agent | LangGraph | Imposé : c'est un mot-clé visé |
| Site | Astro statique sur Vercel | Déjà maîtrisé |

**Ce qui est produit :**

1. `docs/stack.md` : un tableau de décision, une ligne par brique, avec le choix retenu, la raison, les limites gratuites relevées **et la date et le lien de la source**.
2. `.github/workflows/quota-probe.yml` : un workflow lancé à la main qui envoie environ 20 appels à chaque fournisseur retenu et note les en-têtes de quota, les erreurs 429 et la latence.

**Fini quand :** chaque choix de `docs/stack.md` a une source datée, et le test de quotas a tourné dans Actions avec ses chiffres dans le résumé du job.

**Ta décision :** valider la stack. Si un quota est trop serré, on réduit le jeu d'éval ou on ajoute un fournisseur.

## M1 — Le pipeline RAG

**Objectif :** transformer un corpus en base interrogeable, et mesurer la qualité du retrieval avant même d'avoir un agent.

**Comment ça marche :**

1. **Corpus.** Un ensemble de documents sur un seul thème (décision à prendre : technique comme les docs dbt ou DuckDB, ou mémorable comme le football ou la Martinique).
2. **Chunking.** Deux stratégies : taille fixe avec chevauchement, et découpage par structure (titres, paragraphes).
3. **Embeddings.** Chaque chunk est transformé en vecteur par le modèle choisi en M0.
4. **Base vectorielle.** Les vecteurs sont stockés dans un fichier, avec la source de chaque chunk.
5. **Éval du retrieval.** Pour chaque question du jeu de test, on vérifie si les bons passages remontent dans les k premiers résultats (recall@k). On compare les deux stratégies de chunking.

**Coût :** uniquement des appels d'embeddings, une seule fois par stratégie grâce au cache.

**Fini quand :** la base est construite pour les deux stratégies, et un tableau compare leur recall@k.

## M2 — L'agent LangGraph

**Objectif :** un agent qui répond aux questions en plusieurs étapes, et qui enregistre le contexte exact de chacune.

**Le graphe :**

```mermaid
flowchart LR
    S(["Question"]) --> P["Planifier"]
    P --> R["Récupérer<br/>des chunks"]
    R --> D{"Assez<br/>d'information ?"}
    D -- non --> T["Outil<br/>ex. calcul, recherche ciblée"]
    T --> R
    D -- oui --> A["Répondre<br/>avec sources"]
    A --> E(["Fin"])
```

**La trace.** À chaque appel au LLM, l'agent écrit le contexte envoyé, découpé en segments typés : consigne système, chunk retrouvé, sortie d'outil, mémoire, historique. Chaque segment porte un identifiant, une source et un nombre de tokens. C'est ce format qui permet à Context Lab de rejouer une étape avec un contexte modifié.

**Fini quand :** l'agent répond aux 30 questions dans Actions, et chaque réponse a sa trace complète.

## M3 — Les évals et le juge calibré

**Objectif :** pouvoir faire confiance aux chiffres. Sans ce jalon, tout gain annoncé en M5 est invérifiable.

**Ce qui est construit :**

- **Un jeu de 30 questions** multi-étapes, avec réponse attendue et passages nécessaires. Dans certains contextes, on plante des **distracteurs** : des passages plausibles mais inutiles, qui servent à vérifier que l'outil les repère.
- **Deux niveaux de notation :** l'exact match quand la réponse est un fait précis, et un **juge LLM** pour les réponses rédigées.
- **La calibration du juge.** Tu notes toi-même environ 50 réponses (juste, partiellement juste, fausse). On mesure l'accord entre tes notes et celles du juge. On ajuste le prompt du juge jusqu'à un accord jugé suffisant, et on publie ce chiffre.

**Fini quand :** le jeu est versionné, et l'accord juge/humain est mesuré et écrit dans le README.

**Ta décision :** le juge est-il assez fiable pour continuer ? Sinon, on corrige le prompt du juge ou on restreint les questions à celles notables par exact match.

## M4 — Context Lab : les ablations

**Objectif :** mesurer ce qui sert vraiment dans le contexte de chaque étape de l'agent.

**Comment ça marche :**

1. **Ablations hiérarchiques.** On retire d'abord des groupes entiers (tous les chunks, toute la mémoire, tout l'historique). On ne descend au segment individuel que dans les groupes dont le retrait change la réponse. Ça économise beaucoup d'appels.
2. **Répétitions de référence.** On rejoue le contexte complet plusieurs fois pour mesurer le bruit. Un effet plus petit que ce bruit est marqué « dans le bruit ».
3. **Budget.** Avant chaque lancement, le moteur affiche le nombre d'appels et de tokens prévus, et refuse au-delà d'un plafond.
4. **Lots courts dans Actions.** Chaque lancement s'arrête au bout d'environ 15 minutes ou d'un nombre d'appels fixé. Le cache (une réponse par empreinte de prompt) est sauvegardé, et le lancement suivant reprend où on en était.
5. **Validation.** On vérifie que l'outil classe les distracteurs plantés sous les passages nécessaires. Ce taux est le premier chiffre du README.

**Fini quand :** les ablations ont tourné sur les 30 questions, et le taux de validation est calculé.

## M5 — L'optimisation du contexte

**Objectif :** passer de « voici ce qui sert » à « voici une meilleure façon de construire le contexte ».

**Les politiques testées :**

| Politique | Principe |
| --- | --- |
| Top-k réduit | Garder moins de chunks récupérés |
| Élagage par pertinence | Retirer les chunks dont la similarité avec la question est faible |
| Réordonnancement | Placer l'information la plus utile au début et à la fin, pas au milieu |
| Compression | Résumer les sorties d'outils et l'historique au lieu de les garder en entier |
| Mémoire glissante | Ne garder que les dernières étapes, plus un résumé des précédentes |

**Le résultat.** Pour chaque politique, on trace la qualité (selon les évals de M3) en fonction des tokens consommés. La meilleure politique est celle qui garde la qualité de référence avec le moins de tokens. Elle est ensuite appliquée à l'agent.

**Fini quand :** un graphique qualité/tokens compare les politiques, et le gain de la politique retenue est chiffré.

## M6 — Le site : un débogueur de contexte

**Objectif :** montrer le projet en deux minutes à un recruteur.

**Ce que montre la page :**

1. **En haut :** le gain (tokens en moins à qualité égale), le taux de validation et l'accord du juge.
2. **Une trace d'agent rejouée étape par étape :** pour chaque étape, le contexte envoyé, coloré selon ce qui a vraiment servi.
3. **Le graphique qualité/tokens des politiques.**
4. **La méthode et les limites**, en quelques lignes.

Site Astro statique sur Vercel, construit à partir de `results.json`, sans aucun appel à une API quand on le visite.

## Options après M6

- **CrewAI :** refaire la même tâche avec CrewAI et comparer avec LangGraph (tokens, taux d'échec, facilité de débogage).
- **Réplication :** vérifier que la politique optimisée tient sur un autre modèle.

## Comment tu gardes le contrôle

**La règle :** un seul jalon à la fois (« Fais le jalon M0 »). Claude Code s'arrête, résume ce qu'il a fait, ce qu'il a mesuré et ce qui reste incertain. Tu relis, tu coches, puis tu lances le suivant.

**Avant de valider chaque jalon :**

- [ ] M0 — Chaque choix de stack a une source datée, et je comprends pourquoi il a été fait
- [ ] M0 — Le test de quotas a tourné dans Actions et ses chiffres sont réels
- [ ] M1 — Je sais expliquer pourquoi une stratégie de chunking bat l'autre
- [ ] M2 — J'ai lu une trace complète et je comprends chaque segment
- [ ] M3 — J'ai noté moi-même les ~50 réponses de calibration
- [ ] M3 — L'accord du juge me paraît suffisant pour croire les chiffres suivants
- [ ] M4 — Un lot interrompu reprend bien où il s'était arrêté
- [ ] M5 — Le gain annoncé tient quand je relance
- [ ] M6 — Quelqu'un qui ne connaît pas le projet comprend la page en deux minutes

**Les questions à poser à Claude Code en fin de jalon :**

1. Quels chiffres as-tu mesurés, et lesquels sont des estimations ?
2. Quelles dépendances as-tu ajoutées, pourquoi, et combien pèsent-elles ?
3. Combien d'appels API ce jalon a-t-il consommés ?
4. Qu'est-ce qui pourrait casser au jalon suivant ?

## Glossaire

| Terme | En clair |
| --- | --- |
| Ablation | Retirer un élément pour mesurer ce qu'il apportait |
| Ablation hiérarchique | Retirer d'abord des groupes, puis détailler seulement là où ça change quelque chose |
| Agent | Programme où un LLM enchaîne plusieurs étapes et choisit quand appeler des outils |
| Base vectorielle | Base qui retrouve les textes dont le sens est le plus proche d'une question |
| Chunking | Découpage des documents en morceaux avant de les indexer |
| Contexte | Tout le texte envoyé au LLM à une étape donnée |
| Distracteur | Passage plausible mais inutile, planté pour tester l'outil |
| Embedding | Vecteur qui représente le sens d'un texte |
| Juge LLM | LLM chargé de noter les réponses d'un autre LLM |
| LangGraph | Framework qui décrit un agent comme un graphe d'étapes avec un état partagé |
| Politique de contexte | Règle qui décide ce qui entre dans le contexte, et dans quel ordre ou quelle forme |
| RAG | Faire répondre un LLM à partir de documents retrouvés plutôt que de sa mémoire |
| Recall@k | Part des bons passages présents dans les k premiers résultats d'une recherche |
| Trace | Enregistrement du contexte exact envoyé à chaque étape de l'agent |
