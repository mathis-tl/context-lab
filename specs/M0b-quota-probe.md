# Spec M0b : test de quotas (`quota-probe`)

**Jalon :** M0, partie 2 sur 2. **Prérequis :** `docs/stack.md` (specs M0a et M0a2) validé par Mathis, avec les rôles agent et juge choisis. Si `docs/stack.md` n'existe pas ou n'indique pas les fournisseurs retenus : écrire « Bloqué » dans le rapport et t'arrêter.
**Exécutant :** petit modèle. Les tâches T1 à T4 se font en local sans aucun appel API ; T5 est une seconde session, après le run réel.
**Rapport :** remplir la section « Rapport » en fin de fichier, dans ce même fichier.
**Git :** ne rien commiter (la session d'architecture s'en charge).
**Appels API consommés par T1 à T4 :** 0 (tests avec faux transport). Le run réel (environ 20 appels par fournisseur retenu) est lancé par Mathis dans GitHub Actions.

## But

Un workflow `workflow_dispatch` qui envoie environ 20 appels par fournisseur retenu et consigne dans le résumé du job : les en-têtes de quota, les erreurs 429 et la latence. Limite à écrire dans le rapport : environ 20 appels ne peuvent pas mesurer un plafond par jour. Le probe mesure uniquement les en-têtes de quota reçus, le comportement des erreurs 429 et la latence. Les quotas quotidiens restent « lus dans la documentation ou la console » dans `docs/stack.md`, jamais « mesurés ».

## Décisions déjà prises (ne pas les rouvrir)

- Un seul script, bibliothèque standard uniquement pour les appels HTTP (`urllib.request`), pour n'ajouter aucune dépendance d'exécution. Dépendances de développement autorisées : `pytest` et `ruff` seulement.
- Plan des 20 appels par fournisseur : 15 appels espacés (pause = 60 secondes divisées par la limite « requêtes par minute » relevée dans `docs/stack.md`, arrondie au supérieur) puis 5 appels en rafale sans pause, pour observer le comportement à la limite. Les prompts sont minuscules (une phrase, `max_tokens` petit) pour ne pas consommer de quota de tokens inutilement.
- Sur erreur 429 : lire l'en-tête `Retry-After` s'il existe, attendre, réessayer au plus 3 fois par appel, noter chaque 429 dans le résultat. Au-delà de 3 essais : l'appel est marqué « échec 429 » et le script continue.
- Garde-fou de budget (règle de `CLAUDE.md`) : avant tout appel, afficher `calls` et `estimated_tokens` prévus par fournisseur, et refuser de partir (code de sortie non nul, aucun appel) si le total dépasse `--max-calls` (défaut 50). `estimated_tokens` est une estimation : l'afficher comme telle.
- Durée : le script s'arrête de lui-même après 10 minutes au plus (le job a un `timeout-minutes: 15`).
- Fournisseurs sondés : ceux retenus dans `docs/stack.md` (xAI et Gemini, décision de Mathis du 2026-11-27 ; Groq est écarté).
- Garde-fou en dollars (xAI est payant sur un crédit prépayé de 5 dollars, exception inscrite dans `CLAUDE.md`) : le plan affiche aussi `estimated_cost_usd` par fournisseur payant, calculé avec les prix de `docs/stack.md` (estimation, à afficher comme telle). Le script refuse de partir si le total dépasse `--max-usd` (défaut `0.10`, soit 2 % du crédit). Fournisseur gratuit : coût 0.
- Secrets : lus dans les variables d'environnement dont les noms figurent dans `docs/stack.md` (celui de xAI vient de la documentation officielle lue en M0a2, celui de Gemini est `GEMINI_API_KEY`). Le script n'affiche, n'écrit et ne journalise jamais leur valeur, ni l'en-tête `Authorization`. Un test le vérifie.
- Changer de fournisseur = une ligne : les valeurs propres à un fournisseur (URL de base, identifiant de modèle, nom du secret, requêtes par minute) vivent dans un seul dictionnaire `PROVIDERS` en tête de `lab/quota_probe.py`, rempli depuis la section « Configuration de fournisseur » de `docs/stack.md`.

## Tâches

### T1 : Squelette Python

- `pyproject.toml` (Python 3.12, `uv`, `pytest` et `ruff` en dépendances de développement) ; dossier `lab/` avec `__init__.py` ; dossier `tests/`.
- `.claude/check.sh` (exécutable) : `uv run ruff check .` puis `uv run pytest -q`. Durée visée sous 2 minutes. Le hook Stop global le lance.
- Après la création de l'environnement : mesurer `du -sh .venv` et l'indiquer dans le rapport (règle de `CLAUDE.md`).
- Critère : `.claude/check.sh` s'exécute (aucun test à cette étape est acceptable seulement ici).

### T2 : Tests d'abord (rouge), puis `lab/quota_probe.py` (vert)

Chaque fonction reçoit une docstring en français au format de `CLAUDE.md` (Rôle, Entrée, Comment, Sortie, Piège).

| Fonction | Rôle | Tests (faux transport, aucun réseau) |
| --- | --- | --- |
| `build_plan(providers, calls_per_provider)` | Calcule `calls`, `estimated_tokens` et `estimated_cost_usd` par fournisseur | Deux fournisseurs (un payant, un gratuit), 20 appels : totaux exacts, coût du gratuit à 0 ; liste vide : totaux à 0 |
| `check_budget(plan, max_calls, max_usd)` | Refuse si le total d'appels ou le coût estimé dépasse un plafond | Plafond d'appels dépassé : refus ; plafond en dollars dépassé : refus ; égal au plafond : accepté |
| `extract_quota_headers(headers)` | Garde les en-têtes de quota (nom contenant `ratelimit` ou `retry-after`, insensible à la casse) | En-têtes mixtes : seuls les bons sortent ; aucun en-tête : dictionnaire vide |
| `call_with_retry(send, max_retries, sleep)` | Un appel avec réessais sur 429 | 429 puis 200 : 2 essais, un 429 noté ; 429 sur tous les essais : échec 429 ; `Retry-After` respecté via un `sleep` simulé |
| `run_provider(name, config, send, sleep, clock)` | Exécute les 15 appels espacés puis les 5 en rafale ; renvoie par appel : statut, latence (ms), en-têtes de quota, tokens utilisés si la réponse les donne (entrée, sortie, et tokens de raisonnement si le champ existe : la page de prix xAI ne dit pas s'ils sont facturés à part, donc le coût réel peut dépasser l'estimation) | 20 mesures exactement ; 15 pauses simulées puis 0 pause pour la rafale |
| `render_summary(results)` | Markdown pour `$GITHUB_STEP_SUMMARY` : par fournisseur, nombre d'appels, nombre de 429, latence médiane et maximale (ms), en-têtes de quota vus | Aucun 429 : le dire explicitement ; en-têtes absents : « aucun en-tête de quota reçu » |
| Test transverse | Aucun secret dans les sorties | Clé factice dans l'environnement : sa valeur n'apparaît ni dans le résumé, ni dans le JSON, ni dans les messages d'erreur |

- Ordre : écrire les tests, les lancer (ils échouent : coller la sortie rouge dans le rapport), puis le code, puis relancer (vert).
- Point d'entrée : `python -m lab.quota_probe --max-calls N --max-usd X --out results/quota-probe.json`. Il écrit le JSON des mesures et le Markdown du résumé (chemin `$GITHUB_STEP_SUMMARY` s'il existe, sinon sortie standard).
- Réponse illisible ou champ absent : comptée comme « réponse illisible », jamais d'arrêt du script.
- Critère : `.claude/check.sh` passe, sorties collées.

### T3 : `.github/workflows/quota-probe.yml`

- Déclencheur : `workflow_dispatch` seulement, avec les entrées `max_calls` (défaut `50`) et `max_usd` (défaut `0.10`).
- `permissions: contents: read`. `timeout-minutes: 15`. Un job, `runs-on: ubuntu-latest`.
- Étapes : `actions/checkout`, installation de `uv` (action officielle `astral-sh/setup-uv`), `uv python install 3.12`, `uv sync`, exécution de `python -m lab.quota_probe --max-calls ${{ inputs.max_calls }} --max-usd ${{ inputs.max_usd }} --out results/quota-probe.json`, puis `actions/upload-artifact` du JSON.
- Les secrets sont passés par `env:` au seul pas d'exécution du probe, jamais en argument de ligne de commande.
- **Versions des actions :** lire la version majeure actuelle sur la page officielle de chaque action (dépôt de l'action ou GitHub Marketplace), l'écrire dans le rapport avec l'URL et la date de lecture. Ne pas les écrire de mémoire.
- Critère : relire le YAML à la main (indentation, clés) ; ne pas ajouter de dépendance pour le valider. Écrire « non validé par GitHub » dans le rapport tant que le dépôt distant n'existe pas.

### T4 : Rapport de T1 à T3, puis arrêt

Remplir le rapport. Ne pas lancer T5 dans cette session.

### T5 : Seconde session, après le run réel (seulement si le fichier existe)

Prérequis : `results/quota-probe.json` présent (Mathis l'a téléchargé avec `gh run download`). Sinon : « Bloqué : pas de run ».
- Lire le résumé et le JSON avec un script d'agrégation (règle « Lecture des données » de `CLAUDE.md`, pas de lecture intégrale).
- Mettre à jour `docs/stack.md` : section « Mesures du probe » (par fournisseur : nombre d'appels, nombre de 429, latence médiane et maximale en ms, en-têtes de quota réellement reçus), et corriger ou confirmer chaque ligne de « Points non vérifiés » concernée. Si une limite mesurée contredit la documentation : le signaler en tête du rapport, sans trancher.
- Compter les appels réellement consommés par le run, par fournisseur.

## Actions de Mathis (hors exécutant)

Dépôt GitHub public, secrets, fusion de la PR avant le premier `workflow_dispatch`, puis `gh workflow run` et `gh run download` : voir le message de la session d'architecture.

## Critères d'acceptation

- [ ] T1 à T3 : `.claude/check.sh` passe, sortie collée ; sortie rouge initiale collée aussi.
- [ ] Taille de `.venv` mesurée (`du -sh`) et reportée.
- [ ] Aucune valeur de secret dans les sorties (test transverse vert).
- [ ] Le refus de budget est testé, pour le plafond d'appels et pour le plafond en dollars (aucun appel quand un plafond est dépassé).
- [ ] T5 : le coût réel du run en dollars est relevé (console xAI ou en-têtes de réponse si documentés) et comparé à l'estimation.
- [ ] T5 : chaque chiffre de « Mesures du probe » vient d'un vrai run ; les appels consommés sont comptés.

## Rapport (rempli par l'exécutant)

**Résultat en une phrase :**

**Tâches :**
- [ ] T1
- [ ] T2
- [ ] T3
- [ ] T4
- [ ] T5 (seconde session)

**Fichiers créés ou modifiés :**

**Commandes de test et sorties (rouge puis vert) :**

**Taille de `.venv` :**

**Versions des actions GitHub (version, URL, date de lecture) :**

**Chiffres mesurés / estimations :**

**Dépendances ajoutées (nom, poids) :** (attendu : `pytest`, `ruff`, en développement seulement)

**Appels API consommés :** (T1 à T4 : 0 ; T5 : appels du run réel)

**Écarts avec la spec et raisons :**

**Bloqué :**

**Ce qui pourrait casser ensuite :**
