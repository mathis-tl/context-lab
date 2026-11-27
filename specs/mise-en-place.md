# Spec : mise en place (reste à faire)

**Statut :** T1 à T3 terminées. Restent T4, T5 et T6 (T6 validée par l'utilisateur).
**Exécutant :** petit modèle. La session d'architecture ne code pas (voir `rules.md`).
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.

## Déjà fait (ne pas refaire)

| Élément | Résultat |
| --- | --- |
| Obsidian installé | `/Applications/Obsidian.app` présent |
| Vault | `~/Obsidian/Mathis/` : `Projets/context-lab/` (`Etat.md`, `Decisions.md`, `Sessions/`), `Templates/` (`session.md`, `decision.md`), thème Minimal 9.1.4 |
| Skills Obsidian (global, `~/.claude/skills/`) | `defuddle`, `json-canvas`, `obsidian-bases`, `obsidian-cli`, `obsidian-markdown`. `knap` et `obsidian-headless` retirés sur décision de l'utilisateur (sans usage actuel). |
| Références | `~/Obsidian/Ressources/` : `jsoncanvas`, `obsidian-sample-plugin`, `obsidian-help` (réduit à `en/` et `fr/`) |
| Scans `skillspector --no-llm` | Faits. Findings HIGH revus : faux positifs. Help non analysé (0 %). |
| `CLAUDE.md` | Référence corrigée en `projet.md` (racine) |
| Outils réutilisables | Dossier retenu : `scripts/exploration/` (« rerb » était une faute de frappe) |

Actions utilisateur restantes : installer l'extension Web Clipper depuis la boutique officielle ; ouvrir le vault dans Obsidian.

## Retiré de la spec (plus des tâches)

- **Sonde de structure et script d'agrégation :** ce sont des scripts jetables, écrits à la demande dans `$CLAUDE_JOB_DIR/tmp/`. Leur contrat est décrit une fois dans `CLAUDE.md` (T5), pas ici.
- **Rangement :** devient une règle dans `CLAUDE.md` (T5), pas une tâche.

---

## T4 : Hook Minion (garde-fou de lecture)

- **Portée :** projet `context-projet` uniquement.
- **Fichier :** `.claude/hooks/guard-minion-archive.sh` (exécutable, `chmod +x`).
- **Entrée :** JSON sur stdin (format des hooks Claude Code). Champs utiles : `tool_name`, `tool_input.file_path` (outil `Read`), `tool_input.command` (outil `Bash`).
- **Règle de blocage :**
  - `Read` sur un fichier dont l'extension est dans `.json .jsonl .csv .rss .gpkg .sqlite .log .html` et dont la taille dépasse 15 × 1024 octets, ou dont le chemin contient `docs/archive/` : blocage.
  - `Bash` dont la commande commence par `cat`, `head` ou `tail` et vise un fichier répondant au même critère : blocage.
  - Blocage = `exit 2`, message sur stderr : « Utilise une sonde puis un script d'agrégation, voir CLAUDE.md ».
  - Autre cas : `exit 0`.
  - JSON illisible ou champ absent : `exit 0` (le hook ne bloque jamais le travail par erreur).
- **Taille :** `stat -f%z "$chemin"` (macOS).
- **Enregistrement :** `.claude/settings.json` (fichier partagé, pas `settings.local.json`), bloc `hooks.PreToolUse`, `matcher: "Read|Bash"`, commande `"$CLAUDE_PROJECT_DIR/.claude/hooks/guard-minion-archive.sh"`. Ne pas toucher au hook `SessionStart` de `settings.local.json`.
- **Limite à écrire dans le rapport :** le filtre `Bash` lit la commande par motif ; `python3 -c`, `grep`, `sed` ou un pipe le contournent. C'est un garde-fou contre les erreurs courantes, pas une frontière de sécurité.
- **Tests (fichiers de test dans `$CLAUDE_JOB_DIR/tmp/`, jamais dans le dépôt) :**

  | Entrée | Attendu |
  | --- | --- |
  | `Read` sur un `.json` de 20 Ko | exit 2 |
  | `Read` sur un `.json` de 1 Ko | exit 0 |
  | `Read` sur `docs/archive/x.md` | exit 2 |
  | `Bash` : `head -n 5 gros.jsonl` (20 Ko) | exit 2 |
  | `Bash` : `ls -la` | exit 0 |
  | JSON invalide sur stdin | exit 0 |
- **Critère :** les 6 cas donnent le code attendu ; sorties collées dans le rapport.

## T5 : Section « Lecture des données » dans `CLAUDE.md`

- **Portée :** règle du projet, pas globale (à écrire explicitement dans la section).
- **Contenu :**
  1. Interdiction de lire en entier (`Read` ou `cat`) un fichier de données (`.json .jsonl .csv .rss .gpkg .sqlite .log .html`) ou un fichier de plus de 250 lignes pour chercher une mesure ou un filtre.
  2. Si la structure est inconnue : sonde en une commande Python d'une ligne, 5 lignes de sortie au plus (type, clés ou colonnes, nombre d'enregistrements si peu coûteux, 1 enregistrement tronqué à 200 caractères).
  3. Pour une mesure : script Python qui lit le fichier ligne par ligne, applique le filtre, accumule un compteur ou une somme, et n'imprime que 20 lignes au plus. `python3 -I` pour les données externes. Lignes mal formées : comptées et ignorées, jamais d'arrêt.
  4. Rangement : script jetable dans `$CLAUDE_JOB_DIR/tmp/` (ou `/tmp`), jamais dans le dépôt ; outil réutilisable dans `scripts/exploration/`.
  5. Limite : ne couvre pas `.gpkg` et `.sqlite` (binaires, module `sqlite3` de la bibliothèque standard à prévoir séparément).
- **Critère :** `grep -n "Lecture des données" CLAUDE.md` renvoie une ligne.

## T6 : Carte du code dans Obsidian (validée par l'utilisateur)

**But :** retrouver en environ 10 secondes ce que fait un module, ce qu'il importe et qui l'importe, sans lire le code.

- **Prérequis :** du code existe. Au début de M1, `agent/`, `rag/` et `lab/` sont vides. Livrer le générateur sur un jeu de test, l'utiliser réellement à la fin de M1.
- **Fichier :** `scripts/exploration/code_map.py`, bibliothèque standard uniquement (`ast`, `pathlib`), aucune dépendance ajoutée. Lancé avec `python3 -I`.
- **Entrée :** dossiers de code (`agent/ rag/ lab/`) et dossier de sortie, par défaut `~/Obsidian/Mathis/Projets/context-lab/Code/`.
- **Sortie :** une note Markdown par fichier `.py` :
  - frontmatter : `generated: true`, `path`, `type: module`
  - `Rôle` : première ligne de la docstring du module, suivie du reste de cette docstring (ce que le fichier regroupe et pourquoi)
  - `Importe` : liens `[[module]]` vers les modules internes au projet uniquement
  - `Importé par` : les liens inverses
  - **une section `## nom_de_la_fonction` par fonction ou méthode** (publiques, plus toute fonction privée qui a une docstring), qui reprend intégralement la docstring : signature, puis les champs `Rôle`, `Entrée`, `Comment`, `Sortie`, `Piège`. Chaque section est un lien possible : `[[chunking#decouper_fixe]]`.
  - plus une note d'index `Carte.md` listant les modules par dossier, avec la ligne `Rôle` de chacun.
- **Niveau de détail voulu (objectif d'apprentissage de l'utilisateur) :** la note d'une fonction doit permettre de comprendre ce qu'elle fait étape par étape, sans ouvrir le code. Le champ `Comment` donne l'intuition du mécanisme et un exemple chiffré court (par exemple : texte de 1 000 caractères, taille de chunk 400, chevauchement 100, donc chunks aux positions 0, 300 et 600, le dernier de 400 caractères).
- **Comportement :** idempotent (deux lancements de suite donnent des fichiers identiques) ; n'écrase que les notes marquées `generated: true` ; supprime les notes dont le fichier source a disparu ; ne touche jamais aux notes écrites à la main.
- **Convention de docstring (à ajouter à `CLAUDE.md`, en français) :** toute fonction non triviale reçoit une docstring avec ces champs, dans cet ordre :
  ```
  """Rôle en une phrase (ce que la fonction fait dans le monde réel).

  Entrée : chaque paramètre, son type, son unité, ses valeurs interdites.
  Comment : les étapes dans l'ordre, l'intuition du mécanisme, un exemple chiffré court.
  Sortie : ce qui est renvoyé (forme, type, cas vide).
  Piège : ce qui peut mal tourner (cas limite, hypothèse cachée). Omettre si aucun.
  """
  ```
  Le petit modèle qui écrit le code rédige ces docstrings dans le même geste, jalon par jalon ; l'utilisateur les relit (c'est sa relecture de compréhension, voir `projet.md`, « Comment tu gardes le contrôle »). La docstring du code est l'unique source ; la note générée ne se corrige pas à la main.
- **Contrôle de qualité intégré au générateur :** option `--check` qui liste, sans rien écrire, chaque fonction publique sans docstring ou sans champ `Comment`, et renvoie `exit 1` s'il y en a. À brancher plus tard dans `.claude/check.sh` ; l'activation dans `check.sh` est une décision de l'utilisateur, pas de cette tâche.
- **Hors périmètre v1 :** graphe d'appels fonction par fonction (résolution d'appels entre modules peu fiable avec `ast`), fichiers non Python (workflows YAML, `questions.json`, `results.json`). Ces derniers se documentent à la main avec un gabarit `Templates/module.md` (rôle, entrée, comment, sortie, appelé par).
- **Tests (jeu de 3 modules factices dans `$CLAUDE_JOB_DIR/tmp/`) :**

  | Cas | Attendu |
  | --- | --- |
  | Lancement sur les 3 modules | 3 notes + `Carte.md`, liens `Importe` et `Importé par` symétriques |
  | Deuxième lancement sans changement | aucun fichier modifié |
  | Suppression d'un module source | sa note disparaît au lancement suivant |
  | Note écrite à la main dans le dossier | intacte |
  | Module sans docstring | note créée, `Rôle : (docstring manquante)` |
  | Fonction avec les 5 champs | section `## nom` contenant les 5 champs, lien `[[module#nom]]` valide |
  | Fonction publique sans champ `Comment` | `--check` la liste et renvoie `exit 1` ; sans `--check`, la note est créée avec `Comment : (manquant)` |
- **Critère :** 7 cas verts, sortie collée dans le rapport.

---

## Rapport (à remplir par l'exécutant)

**Tâches faites :**
- [ ] T4
- [ ] T5
- [ ] T6 (si validée)

**Fichiers créés ou modifiés :**

**Commandes de test lancées et sorties :**

**Chiffres mesurés et ce qui est estimé :**

**Dépendances ajoutées (nom, poids disque) :**

**Écarts avec la spec et raisons :**
