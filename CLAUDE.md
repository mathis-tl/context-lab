# Context Lab

Un agent RAG construit avec LangGraph, et un banc d'essai qui mesure quelles parties du contexte de l'agent servent vraiment à chaque étape. Le banc d'essai en déduit ensuite une politique de contexte qui garde la qualité des réponses avec moins de tokens.

Lis `projet.md` (à la racine) pour la présentation complète du projet. Ce fichier-ci contient les règles.

Résultat visé : « À qualité égale, l'agent utilise X % de tokens en moins », prouvé par des évals avec un juge LLM calibré.

## Contraintes impératives

- **Coût zéro.** Uniquement des offres gratuites d'API. Aucune API payante, aucun serveur loué. (on outre passe pour grok mathis à 5$ déjà dessus donc on peut y aller avec).
- **Pas de LLM local, pas de PyTorch.** La machine de l'auteur est un MacBook Air M2 avec peu d'espace disque. L'environnement local doit rester léger : indique la taille de `.venv` après chaque changement de dépendances.
- **Tous les appels LLM et embeddings tournent dans GitHub Actions** (dépôt public, runners standard). En local, seulement du développement et de petits tests.
- **Pas de runs longs.** Chaque lancement s'arrête après environ 15 minutes ou au plafond `--max-calls`, selon ce qui arrive en premier. Les lancements reprennent là où ils s'étaient arrêtés grâce à un cache indexé par l'empreinte (hash) de (fournisseur, modèle, paramètres, prompt complet). Une relance sans changement fait zéro appel.
- **Budget.** Avant chaque lancement, affiche les `calls` et `estimated_tokens` prévus par fournisseur ; refuse au-delà du plafond.
- **Quotas.** Respecte les limites par minute et par jour. En cas d'erreur 429, attends puis réessaie un nombre limité de fois. Changer de fournisseur doit se faire en une ligne de configuration.
- **Secrets** uniquement dans les secrets GitHub Actions. Jamais committés, jamais affichés.
- **Frontend :** site statique sur Vercel (offre Hobby), qui lit `results.json`, sans aucun appel API à l'exécution.

## Stack

Pas encore fixée : le jalon M0 la décide à partir de sources à jour. Candidats de départ :
- Agent : LangGraph (imposé).
- LLM de l'agent : offre gratuite de Groq ou Gemini. Juge : un modèle différent de celui de l'agent.
- Embeddings : API Gemini Embedding ou `fastembed` (ONNX, sans PyTorch).
- Base vectorielle : LanceDB ou sqlite-vec (un seul fichier, aucun serveur).
- Python 3.12, `uv`, `pytest`, `ruff`. Site : Astro.

## Concepts clés

- **Trace :** à chaque appel LLM, l'agent enregistre le contexte exact envoyé, découpé en segments typés (`system`, `chunk`, `tool_output`, `memory`, `history`). Chaque segment a un `id`, une `source`, un nombre de `tokens` et, en option, un `role` de vérité terrain (`needed` / `distractor` / `unknown`) qui sert uniquement à la validation.
- **Ablation hiérarchique :** retirer d'abord des groupes entiers (tous les chunks, toute la mémoire, tout l'historique), puis descendre au segment individuel seulement dans les groupes dont le retrait change la réponse.
- **Bruit :** rejouer le contexte complet R fois ; ne signaler un effet que s'il dépasse la variance de référence, sinon le marquer « dans le bruit ».
- **Notation :** exact match quand la réponse est un fait précis ; juge LLM sinon. Le juge est calibré sur environ 50 notes humaines de l'auteur ; le taux d'accord est publié.
- **Politique de contexte :** règle qui décide ce qui entre dans le contexte, dans quel ordre et sous quelle forme (top-k réduit, élagage par pertinence, réordonnancement, compression, mémoire glissante). Les politiques sont comparées sur une courbe qualité / tokens.

## Organisation du dépôt

```
agent/             agent LangGraph, outils, écriture des traces
rag/               chunking, embeddings, base vectorielle, éval du retrieval
lab/               moteur d'ablation, cache, budget, notation, juge, politiques
data/              corpus, questions.json, notes humaines
results/           results.json, cache
site/              site statique Astro
.github/workflows/ quota-probe.yml, index.yml, run-agent.yml, run-lab.yml
docs/              projet.md, stack.md, method.md, limitations.md
```

## Jalons (dans l'ordre, une PR chacun, arrêt et compte rendu après chacun)

**M0 — Stack et quotas.** Rechercher chaque brique dans des sources officielles à jour et écrire `docs/stack.md` : une ligne par brique avec le choix, la raison, les limites gratuites relevées, l'URL de la source et la date de lecture. Puis `quota-probe.yml` (`workflow_dispatch`) : environ 20 appels par fournisseur retenu, avec les en-têtes de quota, les erreurs 429 et la latence dans le résumé du job. Critère : chaque choix est sourcé et daté ; les chiffres du test viennent d'un vrai run.

**M1 — Pipeline RAG.** Corpus, deux stratégies de chunking (taille fixe avec chevauchement ; découpage par structure), embeddings, base vectorielle, éval du retrieval (recall@k) comparant les deux stratégies. Critère : index construit pour les deux ; tableau comparatif.

**M2 — Agent LangGraph.** Planifier → récupérer → (outil si besoin, en boucle) → répondre avec sources. Écrit une trace complète pour chaque appel LLM. Tourne sur le jeu de questions dans Actions. Critère : chaque réponse a sa trace complète.

**M3 — Évals et juge calibré.** Environ 30 questions multi-étapes avec réponses attendues et passages nécessaires, certains contextes contenant des distracteurs plausibles plantés. Exact match + juge LLM. Calibration sur les ~50 notes de l'auteur ; publier le taux d'accord. Critère : jeu d'éval versionné ; taux d'accord dans le README. S'arrêter pour que l'auteur décide si le juge est assez fiable.

**M4 — Ablations de Context Lab.** Ablation hiérarchique, estimation du bruit, vérification du budget, lancements courts et reprenables dans Actions. Validation : taux auquel les distracteurs plantés sont classés sous les segments nécessaires. Critère : ablations faites sur tout le jeu ; taux de validation calculé.

**M5 — Optimisation du contexte.** Implémenter et comparer les politiques de contexte sur une courbe qualité / tokens ; appliquer la meilleure à l'agent. Critère : graphique et gain chiffré qui tient à la relance.

**M6 — Site.** « Débogueur de contexte » statique : gain principal, taux de validation, accord du juge ; une trace d'agent rejouée étape par étape avec le contexte coloré selon son utilité ; graphique des politiques ; méthode et limites en quelques lignes. Critère : fonctionne avec `results.json` seul.

**Options :** comparaison avec CrewAI sur la même tâche ; réplication sur un autre modèle.

## Règles de travail

- Un seul jalon à la fois. À la fin, rendre compte : ce qui a changé, ce qui a été mesuré ou estimé, les dépendances ajoutées (pourquoi, et leur poids sur le disque), les appels API consommés, ce qui pourrait casser ensuite.
- Ne jamais avancer un chiffre (quota, vitesse, coût, taille) qui n'a pas été mesuré ou lu dans une source officielle datée. Marquer les estimations comme telles.
- Petits commits, messages conventionnels, tests pour `rag/` et `lab/`.
- Ne pas ajouter de dépendance sans dire pourquoi et combien elle pèse.
- Le README s'adresse à un recruteur qui le lit en 2 minutes : gain principal et un graphique d'abord, puis la méthode, puis les limites, puis comment reproduire.

## Lecture des données

Règle propre à ce projet (pas globale).

1. Ne jamais lire en entier (`Read` ou `cat`) un fichier de données (`.json .jsonl .csv .rss .gpkg .sqlite .log .html`) ni un fichier de plus de 250 lignes pour chercher une mesure ou un filtre. Le hook `.claude/hooks/guard-minion-archive.sh` bloque les cas courants.
2. Structure inconnue : une sonde Python d'une ligne, 5 lignes de sortie au plus (type, clés ou colonnes, nombre d'enregistrements si peu coûteux, 1 enregistrement tronqué à 200 caractères).
3. Mesure : script Python qui lit le fichier ligne par ligne, applique le filtre, accumule un compteur ou une somme, et n'imprime que 20 lignes au plus. `python3 -I` pour les données externes. Lignes mal formées : comptées et ignorées, jamais d'arrêt.
4. Rangement : script jetable dans `$CLAUDE_JOB_DIR/tmp/` (ou `/tmp`), jamais dans le dépôt ; outil réutilisable dans `scripts/exploration/`.
5. Limite : ne couvre pas `.gpkg` et `.sqlite` (binaires ; module `sqlite3` de la bibliothèque standard à prévoir séparément).

## Convention de docstring

Toute fonction non triviale reçoit une docstring en français avec ces champs, dans cet ordre :

```
"""Rôle en une phrase (ce que la fonction fait dans le monde réel).

Entrée : chaque paramètre, son type, son unité, ses valeurs interdites.
Comment : les étapes dans l'ordre, l'intuition du mécanisme, un exemple chiffré court.
Sortie : ce qui est renvoyé (forme, type, cas vide).
Piège : ce qui peut mal tourner (cas limite, hypothèse cachée). Omettre si aucun.
"""
```

Le code et sa docstring sont rédigés dans le même geste, jalon par jalon ; l'utilisateur relit les docstrings. La docstring est l'unique source : les notes générées par `scripts/exploration/code_map.py` ne se corrigent pas à la main.
