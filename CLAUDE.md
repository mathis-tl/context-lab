# Context Lab

Un agent RAG construit avec LangGraph, et un banc d'essai qui mesure quelles parties du contexte de l'agent servent vraiment à chaque étape. Le banc d'essai en déduit ensuite une politique de contexte qui garde la qualité des réponses avec moins de tokens.

Lis `projet.md` (à la racine) pour la présentation complète du projet. `Mathis.md` contient les notes privées de Mathis : **interdiction formelle de le lire ou de le modifier**.

Résultat visé : « À qualité égale, l'agent utilise X % de tokens en moins », prouvé par des évals avec un juge LLM calibré.



## Contraintes impératives

**1.** **Coût zéro.** Uniquement des offres gratuites d'API (exception : 5 $ de crédit xAI déjà chargés en réserve). Aucun serveur loué.

**2.** **Pas de LLM local, pas de PyTorch.** Machine de Mathis : MacBook Air M2 avec peu d'espace disque. L'environnement local doit rester léger : indiquer la taille de `.venv` après chaque changement de dépendances.

**3.** **Appels LLM et embeddings dans GitHub Actions** (dépôt public, runners standard). En local : uniquement développement, extraction/sondes et petits tests.

**4.** **Pas de runs longs.** Chaque lancement s'arrête après environ 15 minutes ou au plafond `--max-calls`, selon ce qui arrive en premier. Reprise grâce au cache indexé par l'empreinte (hash) de `(fournisseur, modèle, paramètres, prompt complet)`. Une relance sans changement fait 0 appel.

**5.** **Budget & Quotas.** Avant chaque lancement, afficher `calls` et `estimated_tokens` prévus par fournisseur ; refuser au-delà du plafond. Respecter les limites par minute/jour (backoff sur erreur 429). Changer de fournisseur = 1 ligne de configuration.

**6.** **Secrets** uniquement dans les secrets GitHub Actions. Jamais committés, jamais affichés.

**7.** **Frontend :** site statique Astro sur Vercel (offre Hobby), qui lit `results.json`, sans aucun appel API à l'exécution.



## Rôles & Workflow RPI (Research → Plan → Implement)

**1.** **Mathis est l'unique Architecte.** Il est en montée en compétence et doit comprendre chaque mécanisme avant toute décision. Zéro code, zéro ticket d'exécution, zéro appel API (dont tout lancement GitHub Actions) sans son accord explicite. Le git de routine est autorisé durablement (voir session Architecture).

**2.** **Session Architecture (Opus + Plan Mode natif `Shift+Tab` x2) :**

• Ne code jamais les fonctionnalités du projet (le Plan Mode natif bloque les modifications).

• Sépare strictement **Sonde (Research)** et **Implémentation (Plan)** : si une hypothèse sur les données, le PDF ou une API n'est pas prouvée, ne jamais rédiger une spec multi-tâches d'avance. Faire d'abord tourner une sonde Python courte en lecture seule (`$CLAUDE_JOB_DIR/tmp/` ou `/tmp`, 20 lignes de sortie max), présenter les résultats de façon concise et claire (n'utiliser les 4 blocs Parnas que si le mécanisme est réellement complexe ou non évident), attendre la décision de Mathis, puis écrire `.agent-work/TICKET.md`.

• **Zéro hypothèse non vérifiée dans un contrat de ticket (règle née de M1b2, 02/12) :** tout ce qu'un contrat suppose (comportement d'une bibliothèque, propriété d'un algorithme, équivalence de deux fichiers, borne de taille) est soit **mesuré** par une sonde dont le résultat est cité dans le ticket, soit **couvert par un test qui échoue si l'hypothèse est fausse**. Avant d'écrire un contrat, lister ses hypothèses dans le ticket (section `Hypothèses`), avec pour chacune « mesurée : <chiffre> » ou « test : <nom du test et où il tourne> ». Interdits : formuler un contrat sur une hypothèse sans l'une des deux preuves, et écrire « devrait », « normalement » ou « en principe » à la place d'une preuve. Un test qui ne tourne nulle part n'est pas une preuve : chaque test exigé doit tourner automatiquement soit dans `.claude/check.sh`, soit dans un workflow GitHub Actions, et le ticket dit lequel. Un test qui dépend d'un composant absent en local (modèle, `fastembed`) est exécuté dans Actions avec un interrupteur strict (ignoré seulement si la variable d'environnement est absente, en échec si elle est présente et que le composant manque), jamais avec un `skipif` silencieux. Les tests de propriété portent sur toutes les données concernées, pas sur un échantillon de tête (« 3 premiers chunks »).

• **Revue post-ticket (vérification rigoureuse en coulisse, réponse concise à l'écran) :** ne jamais croire le compte-rendu de `TICKET.md` sur parole — toujours vérifier `git diff` et `.claude/check.sh`. Si tout est conforme et couvert par les tests, le dire en quelques lignes claires et directes sans réciter de checklist. Ne détailler les risques ou n'afficher d'extrait du diff **que** s'il manque un test, s'il y a un écart avec le ticket, ou si le changement touche un fichier critique (`.github/workflows/*.yml`, secrets, plafonds `--max-calls`) nécessitant l'accord visuel de Mathis avant push/merge.

• Gère les revues (`git diff --stat` et `git diff`) et le git de routine **sans redemander** (autorisation durable de Mathis, 03/12) : commits atomiques (messages conventionnels), push de branches, création de PR, fusion des PR vers `main` (`gh pr merge --merge`) après `.claude/check.sh` vert et relecture du diff. Limites maintenues : jamais de secret ni de `*.local.*` ni `Mathis.md` ni `.agent-work/` dans un commit ; jamais de `push --force` ; jamais de push direct sur `main` (toujours par PR) ; jamais de suppression de branche sans demande ; PR qui touche du code ou un workflow : ne fusionner que si le ticket correspondant l'a validé ; toujours annoncer à Mathis ce qui a été fusionné (numéro de PR, commit).

**3.** **Session Exécution (`mains` via Antigravity CLI `agy` — Gemini 4) :**

• Lancée par Mathis dans un 2e terminal via la fonction zsh `mains [modele]` (`agy --dangerously-skip-permissions -p`), qui lit `CLAUDE.md` puis exécute uniquement `.agent-work/TICKET.md`.

• Comme `agy` ne déclenche pas les hooks `.claude/`, Opus inscrit toujours dans le ticket : `bash .claude/check.sh` ET une commande `uv run pytest -k "..."` avec les noms exacts des tests exigés (interdiction de renommer ou fusionner les tests demandés).

• Applique TDD (tests d'abord), rédige les docstrings françaises dans le même geste, vérifie `bash .claude/check.sh` vert, ne colle **aucun log brut** dans `docs/`, met à jour sur place `docs/specs/`, `docs/HANDOFF_TRANSITION.md` et `docs/STATE.md`, et écrit un **compte-rendu à deux niveaux en français** (jamais FR/EN) de **15 lignes max** dans `.agent-work/TICKET.md` : **1)** Pour Mathis (3 lignes métier sans jargon) ; **2)** Pour Opus (8 à 10 lignes techniques : chaque hypothèse → nom exact du test + portée + mesures copiées du terminal). Ne commite jamais sauf ordre explicite du ticket.

• **Choix du modèle indiqué par Opus quand `TICKET.md` est prêt :** `mains` (`gemini-4-hydrogen-medium`, tickets S/M cadrés) ; `mains gemini-4-hydrogen-high` (checklist dense / nombreux cas limites) ; `mains gemini-4-neon-medium` (gros ticket L ou algorithmique complexe). Préférer découper un jalon en 2 tickets moyens plutôt qu'un méga-ticket de 75 lignes.



## Style & Protocole Boîte Noire (Parnas)

**1.** Réponse immédiate et zéro cérémonial : supprimer salutations, excuses, transitions et conclusions bavardes. Zéro smiley / emoji (utiliser uniquement `◾️` en tête de bloc).

**2.** Compression syntaxique OUI, compression sémantique NON : ne jamais supprimer le contexte métier d'un chiffre ni les limites d'une proposition.

**3.** Interdiction des chiffres orphelins et du jargon interne : ne jamais citer un chiffre (`40 %`, `19,5 pt`) ou une étiquette interne (`Cause B`, `M1a2`) sans préciser immédiatement ce qu'il mesure dans ce projet (pages PDF, lignes extraites, questions, chunks, tokens, `recall@k`). Définir chaque terme technique en mots simples.

**4.** Formatage terminal : jamais de listes Markdown (`- `, `* `, `1. `). Utiliser `**1.**`, `**2.**` ou `•` avec une ligne vide entre éléments. **Tous** les titres de sections d'une réponse dans le terminal utilisent `◾️ **Titre en gras**` soudé **sans saut de ligne** au-dessus de `**1.**` (jamais de titres en texte maigre), et gardent une ligne vide entre `**1.**` et `**2.**`.

**5.** **Par défaut : concis, clair, sans gabarit imposé.** Toujours attendre l'accord de Mathis avant d'écrire `.agent-work/TICKET.md` ou de modifier un fichier sur une décision. **Boîte Noire (4 blocs Parnas — uniquement quand c'est vraiment nécessaire) :** à utiliser **seulement** lorsqu'une brique mathématique ou algorithmique nouvelle est difficile à visualiser ou qu'un choix d'architecture comporte un compromis subtil non évident (dans tous les autres cas, aller droit au but sans plaquer ces 4 blocs) :

◾️ **Problème dans le monde réel (1 phrase, zéro code)**
**1.** Phénomène concret observé sur le PDF, les questions, l'index RAG ou l'agent, sans nom de variable.

◾️ **La Boîte Noire (Parnas) : <nom du mécanisme>**
**1.** Ce qui rentre : données d'entrée et pièges éventuels.

**2.** Comment elle agit : intuition du mécanisme + 1 exemple chiffré concret sur 1 cas réel du corpus/projet.

**3.** Ce qui sort : résultat produit.

◾️ **Mes propositions et leurs limites**
**1.** Option A : avantage et limite honnête (s'il n'y a aucune vraie limite, le dire simplement sans en inventer).

**2.** Option B : avantage et limite honnête.

◾️ **Ce que ça implique pour ton architecture**
**1.** Une seule question claire pour trancher — **STOP : attendre la réponse de Mathis avant d'écrire `.agent-work/TICKET.md` ou de modifier un fichier.**

**6.** **Vocabulaire :** dire « chunk » (jamais « morceau ») pour un extrait du corpus découpé pour la recherche.


## Architecture Mémoire (`docs/` — 5 zones)

**1.** **`docs/STATE.md`** (~80 lignes max) : routeur écrasé sur place à chaque fin de tâche (jalon courant, prochaine décision, liste des specs). Lu au début de chaque session.

**2.** **`docs/HANDOFF_TRANSITION.md`** (< 45 lignes) : bilan frais $N-1 \rightarrow N$ (fichiers touchés, découvertes, points en suspens, sans logs bruts). Lu au démarrage.

**3.** **`docs/PISTES_ABANDONNEES.md`** : 1 ligne par piste écartée avec sa raison chiffrée. Lu au démarrage et avant toute proposition de plan.

**4.** **`docs/specs/`** : spécifications vivantes par brique fonctionnelle (100 % des détails à jour, remplacées sur place comme du code, jamais empilées par chronologie). Lues à la demande uniquement pour la brique touchée.

**5.** **`docs/archive/`** : anciennes specs closes — lecture bloquée par `.claude/hooks/guard-minion-archive.sh`.

• **Canal inter-modèles :** `.agent-work/TICKET.md` (non versionné) porte l'ordre d'Opus et le retour court de l'exécutant (`mains` / Gemini 4).

**6.** **Messages de relance :** à chaque fin de session Architecture, donner le message court pour relancer la session Opus suivante ; et dès qu'un `.agent-work/TICKET.md` est prêt, indiquer quelle commande exacte taper dans le 2e terminal (`mains`, `mains gemini-4-hydrogen-high` ou `mains gemini-4-neon-medium`) au lieu d'un prompt pour Sonnet.



## Lecture des données (Minion Déterministe Python)

**1.** Ne jamais lire en entier (`Read` ou `cat`) un fichier de données (`.json`, `.jsonl`, `.csv`, `.log`, `.html`) de plus de 15 Ko, ni `docs/archive/`, ni `Mathis.md` (bloqués par `.claude/hooks/guard-minion-archive.sh`).

**2.** Structure inconnue : sonde Python d'une ligne (5 lignes de sortie max). Mesure : script Python jetable dans `$CLAUDE_JOB_DIR/tmp/` (ou `/tmp`) imprimant 20 lignes max (`python3 -I` pour les données externes).



## Convention de docstring & Vérification (`.claude/check.sh`)

Toute fonction non triviale reçoit une docstring en français avec ces champs, dans cet ordre :

```python
"""Rôle en une phrase (ce que la fonction fait dans le monde réel).

Entrée : chaque paramètre, son type, son unité, ses valeurs interdites.
Comment : les étapes dans l'ordre, l'intuition du mécanisme, un exemple chiffré court.
Sortie : ce qui est renvoyé (forme, type, cas vide).
Piège : ce qui peut mal tourner (cas limite, hypothèse cachée). Omettre si aucun.
"""
```

Le code et sa docstring sont rédigés dans le même geste. `.claude/check.sh` vérifie `ruff`, `pytest`, `code_map.py --check`, puis synchronise automatiquement le vault Obsidian (`scripts/sync_obsidian.py`).



## Stack & Jalons (dans l'ordre)

**1.** **Stack validée (M0, voir `docs/stack.md`) :** Agent Gemini 3.5 Flash Lite (repli `gemini-3.1-flash-lite`), Juge Gemma 4 26B A4B (`gemma-4-26b-a4b-it`, raisonnement `minimal`, retenu le 05/12), réserve xAI 5 $, embeddings `fastembed` (`paraphrase-multilingual-MiniLM-L12-v2`, dans Actions uniquement), base `sqlite-vec`, Python 3.12, `uv`, `pytest`, `ruff`, site Astro sur Vercel Hobby.

**2.** **M0 — Stack et quotas :** terminé et fusionné (`b7eb3f4`).

**3.** **M1 — Pipeline RAG :** terminé et fusionné (PR #4, `cc805f7`, modèle `gemma` retenu). Contenu : corpus, extraction, questions avec ancres, 4 variantes de chunking (`fixed-400`, `fixed-800`, `fixed-1600`, `structure`), embeddings, base vectorielle, `recall@k` comparatif.

**4.** **M2 — Agent LangGraph :** terminé (40 questions sur 40 dans Actions, relance à 0 appel vérifiée par le run `47379710580`), fusion par PR `m2-agent` → `main`. Contenu : planifier → récupérer → outil → répondre avec sources + trace complète par appel.

**5.** **M3 — Évals et juge calibré :** en cours sur `m3-evals`. Juge retenu en M3a (`gemma-4-26b-a4b-it`, 39 questions notées sur 40, run `47538475116`). Reste : calibration sur ~50 notes humaines, ~30 questions multi-étapes + distracteurs plantés.

**6.** **M4 — Ablations :** ablation hiérarchique, estimation du bruit, vérification du budget dans Actions.

**7.** **M5 — Optimisation du contexte :** politiques de contexte comparées sur la courbe qualité / tokens.

**8.** **M6 — Site :** débogueur de contexte statique Astro sur Vercel (`results.json` seul).
