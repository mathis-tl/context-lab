# Stack Context Lab : choix proposés et preuves

**Statut :** brouillon proposé à Mathis, non validé. Les choix ne sont pas décidés ici.
**Date de lecture des sources :** 2026-11-27 (date de la session). Les chiffres marqués « mesuré » viennent d'installations ou de téléchargements réels ; les autres viennent des pages officielles citées.
**Règle :** « Non publié » signifie que la page officielle lue ne donne pas la valeur. Rien n'est déduit de mémoire.
**Mise à jour M0a2 :** Groq est inaccessible pour Mathis (2026-11-27). L'agent passe à xAI, avec l'exception de `CLAUDE.md` à la règle « coût zéro » : crédit prépayé de 5 $.

## 1. Tableau de décision

| Brique | Choix proposé | Raison | Limites gratuites relevées (unité, modèle) | Poids mesuré (Mo) | Source (URL) | Date de lecture |
|---|---|---|---|---|---|---|
| LLM agent | xAI `grok-4.3` (provisoire ; rôles à trancher, voir section 3) | Prix d'entrée et de sortie les plus bas relevés : 1,25 $ et 2,50 $ par million de tokens (moins de 200 000 tokens par requête) ; fenêtre 1 000 000 tokens. Les variantes `grok-4.20-*` ont le même prix | Pas de palier gratuit : crédit prépayé de 5 $. Palier T0 par défaut (dépense cumulée < 50 $) : `grok-4.3` = 37 requêtes/s et 10 M tokens/min. RPM et RPD : **non publiés** | n/a | https://docs.x.ai/docs/models ; https://docs.x.ai/docs/rate-limits ; https://docs.x.ai/docs/key-information/billing | 2026-11-27 |
| LLM juge | Gemini `gemini-3.1-flash-lite` | Fournisseur différent de l'agent (évite qu'un modèle se juge lui-même). Listé avec entrée et sortie gratuites, non déprécié | Quota RPM/TPM/RPD gratuit : **non publié** pour ce modèle. Palier gratuit : les données servent à améliorer les produits (« Oui ») | n/a | https://aistudio.google.com/docs/pricing ; https://aistudio.google.com/docs/rate-limits | 2026-11-27 |
| Embeddings | fastembed + `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions) | Local, ONNX, sans PyTorch, sans quota d'API. Licence apache-2.0. Fiche : « 50 languages » | Aucun quota (local). Modèle téléchargé : 0,22 Go (fastembed) ; cache mesuré 240 Mo. Français : **non confirmé** (liste des langues absente de la fiche lue) | venv fastembed 147 (mesuré, avant modèle) ; cache modèle 240 (mesuré) | https://pypi.org/pypi/fastembed/json ; https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 2026-11-27 |
| Base vectorielle | sqlite-vec 0.1.9 | Un seul fichier, aucun serveur, aucune dépendance installée (venv 1 paquet). Ne tire ni pyarrow ni numpy | Sans objet (local) | venv 0,256 (mesuré) | https://pypi.org/project/sqlite-vec/ ; https://pypi.org/pypi/sqlite-vec/json | 2026-11-27 |
| Agent | LangGraph 1.2.24 | Imposé par `CLAUDE.md`. Python ≥ 3.10 (déclaré) | Sans objet | 31 (venv mesuré, 38 paquets) | https://pypi.org/pypi/langgraph/json ; https://pypi.org/project/langgraph/ | 2026-11-27 |
| Site | Astro statique sur Vercel Hobby | Gratuit, aucun appel API à l'exécution (`results.json` seul) | Hobby : Fast Data Transfer 100 Go/mois ; Fast Origin Transfer 10 Go/mois ; 100 déploiements/jour ; 1 000 000 invocations de fonctions/mois. **Usage réservé « personal or non-commercial use »** (conditions Vercel, section 4) | n/a | https://vercel.com/docs/plans/hobby ; https://vercel.com/legal/terms | 2026-11-27 |
| Exécution | GitHub Actions, dépôt public | Runners standard gratuits en dépôt public (formulation officielle : « remains free ») | Job : 6 h max ; workflow : 35 jours max ; cache : 10 Go par dépôt ; concurrence plan Free : 20 jobs ; rétention par défaut des artefacts : **non trouvée** | n/a | https://docs.github.com/en/actions/reference/limits ; https://docs.github.com/en/billing/concepts/product-billing/github-actions | 2026-11-27 |

### Données envoyées à xAI (lu dans la FAQ sécurité de l'API)

Source : https://docs.x.ai/developers/faq/security (lue le 2026-11-27 ; date de mise à jour de la page : **non publiée**).

- **Rétention par défaut :** requêtes et réponses chiffrées au repos, conservées 30 jours pour audit en cas d'abus suspecté, puis supprimées automatiquement.
- **Entraînement :** la FAQ affirme que l'éditeur n'entraîne pas sur les entrées et sorties API sans autorisation explicite.
- **Zero Data Retention (ZDR) :** activable par un administrateur dans la Console (Team Settings). Portée : toute l'équipe, impossible par clé. Il désactive l'API Responses avec état, Files, Collections et Batch. Chaque réponse porte l'en-tête `x-zero-data-retention` (`"true"` ou `"false"`).
- **Conditions d'utilisation** (https://x.ai/legal/terms-of-service) : **non lues** (HTTP 403 à la lecture). Ce que disent les conditions sur les données reste à vérifier.

## 2. Budget

Estimation de `projet.md` : environ 300 appels, en 3 ou 4 lots. **Estimation, non mesurée.**

**Hypothèses (toutes des estimations, non mesurées) :**
- Appel agent : 3 000 tokens en entrée, 500 en sortie. Valeurs proposées par la spec ; `projet.md` ne donne pas de taille par appel.
- Appel juge : 800 tokens en entrée, 200 en sortie. Juge court (note et justification brève) : estimation de cette session.
- Prix lus dans https://docs.x.ai/docs/models le 2026-11-27. Tous nos appels restent sous 200 000 tokens, donc le tarif de base s'applique.
- Pas de cache de prompt pris en compte (le tarif cache existe : 0,20 $ par million pour `grok-4.3`, mais l'application automatique n'est pas vérifiée).
- Tokens de raisonnement : la page de prix ne dit pas s'ils sont facturés à part. Non pris en compte.

**Formule :** coût par appel = tokens_entrée × prix_entrée / 1 000 000 + tokens_sortie × prix_sortie / 1 000 000.

**Rôle agent (3 000 / 500 tokens) :**
- Modèle le moins cher (`grok-4.3`, `grok-4.20-*`, 1,25 $ / 2,50 $) : 0,00375 + 0,00125 = **0,005 $ par appel**. 300 appels = 1,50 $, soit **30 %** du crédit de 5 $. Crédit : au maximum 1 000 appels (5 / 0,005).
- Modèle le plus cher (`grok-4.6`, `grok-4.7`, `grok-4.5` : 2,00 $ / 6,00 $) : 0,006 + 0,003 = **0,009 $ par appel**. 300 appels = 2,70 $, soit **54 %** du crédit. Crédit : au maximum 555 appels (5 / 0,009).

**Rôle juge (800 / 200 tokens) :**
- Modèle le moins cher : 0,001 + 0,0005 = **0,0015 $ par appel**. 300 appels = 0,45 $ (**9 %**). Crédit : au maximum 3 333 appels.
- Modèle le plus cher : 0,0016 + 0,0012 = **0,0028 $ par appel**. 300 appels = 0,84 $ (**17 %**). Crédit : au maximum 1 785 appels.

**Agent et juge tous les deux sur xAI (300 + 300 appels) :** de 1,95 $ (39 %) à 3,54 $ (71 %) du crédit, selon les modèles choisis.

**Palier :** le crédit de 5 $ laisse Mathis au palier T0 (T1 demande 50 $ de revenus cumulés, et un palier ne redescend jamais). Au palier T0 : 300 appels agent × 3 500 tokens ≈ 1,05 M tokens, et 300 appels juge × 1 000 tokens ≈ 0,3 M tokens. Les limites T0 de `grok-4.3` (10 M tokens/min, 37 requêtes/s) ne sont pas atteintes. Chiffres calculés, pas mesurés. Les RPM et RPD ne sont **pas publiés** ; la page dit seulement que le débit par seconde vaut « RPM / 48 ».

**Recharge automatique et plafond (à vérifier par Mathis) :**
- La facturation mensuelle est **désactivée par défaut** (limite à 0 $) : sans elle, les requêtes sont rejetées quand le crédit est épuisé. Cela protège le plafond de 5 $, à condition de ne pas l'activer.
- La recharge automatique existe : elle achète des crédits quand le solde passe sous un seuil, avec un montant minimum de 5 $ et un plafond mensuel. **Un achat de 5 $ peut donc dépasser le crédit initial** jusqu'à ce plafond. Le chemin de menu exact et la procédure de désactivation ne sont **pas publiés**. Page de facturation : https://console.x.ai/team/default/billing (Billing → API spend management).

| Fournisseur | Usage | Appels prévus | Quota quotidien gratuit relevé | Couverture |
|---|---|---|---|---|
| xAI | LLM agent | 300 (estimation) | RPM et RPD : **non publiés** ; T0 `grok-4.3` : 37 requêtes/s, 10 M tokens/min | 1,50 à 2,70 $ sur 5 $ |
| Gemini | LLM juge | 300 (estimation) | Non publié pour `gemini-3.1-flash-lite` | Non calculable |
| Gemini | Embeddings (si retenu à la place de fastembed) | 0 à prévoir avec fastembed | Non publié | Sans objet avec fastembed |

**Plafond de dépense : 5 $ (exception de `CLAUDE.md`). Recharge automatique à vérifier par Mathis.**

Aucun calcul de couverture Gemini n'est possible à partir des sources lues.

## 3. Rôles (proposition, Mathis choisit)

Trois répartitions possibles. Les dollars sont ceux de la section 2 (300 appels agent, 300 appels juge). Aucune n'est tranchée ici.

**A. Agent xAI, juge Gemini (configuration actuelle de la table).**
- Dépense : agent 1,50 à 2,70 $ (30 à 54 % du crédit) ; juge 0 $.
- Dépendance aux quotas Gemini : les 300 appels juge dépendent d'un quota **non publié**.

**B. Agent Gemini, juge xAI.**
- Dépense : juge 0,45 à 0,84 $ (9 à 17 % du crédit) ; agent 0 $.
- Dépendance aux quotas Gemini : les 300 appels agent, plus gros en tokens, dépendent d'un quota **non publié**. C'est la dépendance la plus lourde des trois.

**C. Deux modèles xAI différents (agent et juge).**
- Dépense : 1,95 à 3,54 $ (39 à 71 % du crédit), selon les modèles choisis.
- Dépendance aux quotas Gemini : aucune. Un seul fournisseur payant, avec le plafond de 5 $ à surveiller.
- Le juge doit rester un modèle différent de celui de l'agent (règle de `projet.md`).

## 4. Alternatives écartées

- **Groq `llama-3.3-70b-versatile`** (ancien agent provisoire) : écarté, « inaccessible pour Mathis le 2026-11-27 ». Travail conservé : fenêtre 131 072 tokens, sortie max 32 768 tokens (https://console.groq.com/docs/models) ; quota gratuit **non publié** ; plan Developer (payant, non compté) pour `openai/gpt-oss-120b` : 30 RPM, 1 000 RPD, 8 000 TPM, 200 000 TPD (https://console.groq.com/docs/rate-limits ; lu le 2026-11-27).
- **Gemini `gemini-2.5-flash`, `gemini-2.5-pro`** : dépréciés sur la page des modèles lue.
- **Gemini `gemini-2.5-flash-lite`** : la même page indique « réservé aux anciens utilisateurs ». Écarté au profit de `gemini-3.1-flash-lite`.
- **Gemini « Gemini Decision 1 »** (200 RPM, 50 000 TPM, 10 000 RPD, gratuit) : seul chiffre gratuit numérique trouvé sur la page des quotas, mais l'identifiant API n'est pas confirmé et le nom n'apparaît pas dans la liste des modèles. Non utilisé.
- **LanceDB 0.41.0** : tire pyarrow 26.0.1 (125 Mo) et numpy 2.5.5 (22 Mo) ; venv 317 Mo (mesuré). Non retenu pour un besoin qui tient dans un fichier SQLite.
- **Gemini `gemini-embedding-2`** (3072 dimensions par défaut, 128 à 3072) : possible, mais quota gratuit non publié dans les pages lues, et appel API ajouté au budget. Gardé en alternative.
- **`multilingual-e5-large`** (fastembed, 1024 dimensions, 2,24 Go) : non retenu à cause du téléchargement. Non mesuré.
- **Troisième fournisseur de LLM** : non recherché. Aucune source officielle lue ne le désigne comme gratuit sans carte.

## 5. Points non vérifiés

**xAI :**
- **Conditions d'utilisation** (https://x.ai/legal/terms-of-service) : HTTP 403, non lues. L'usage des données n'est vérifié que par la FAQ sécurité.
- **Nom de l'éditeur** : la FAQ sécurité désigne l'éditeur sous le nom « SpaceXSI ». À confirmer avant de s'appuyer sur ses engagements sur les données.
- **Limites RPM et RPD** : non publiées. Seules RPS et TPM sont publiées, par palier et par modèle.
- **En-têtes de quota** (`x-ratelimit-*` ou équivalent) : non publiés. La page ne documente que le 429. **À confirmer par le probe M0b.**
- **Compatibilité OpenAI** : non affirmée en toutes lettres. Les exemples de code utilisent le SDK OpenAI avec `base_url="https://api.x.ai/v1"`. **À confirmer par le probe M0b.**
- **Recharge automatique** : chemin de menu et procédure de désactivation non publiés. **Mathis doit la vérifier dans la console.**
- **URL de base** : `https://api.x.ai/v1`, lue dans les exemples seulement (la page ne la donne pas dans une phrase). Un endpoint US `https://us.api.x.ai/v1` apparaît dans un extrait de recherche, **non lu sur la page**.
- **Restriction des clés (IP, datacenter, GitHub Actions)** : aucune restriction trouvée dans les pages lues ; « non publié ». Les clés sont liées à une équipe et une gestion par liste de contrôle existe pour le modèle et l'endpoint (extrait de recherche, non lu directement).
- **Carte bancaire** : non lu. La page de facturation mentionne l'ajout d'un moyen de paiement, sans dire s'il est requis pour créer une clé.
- **Date de mise à jour de la page des modèles** : non publiée.
- **Tokens de raisonnement** : facturation non précisée (voir section 2).

**Autres (inchangés) :**
- **Gemini :** quotas gratuits pour les modèles texte et pour les embeddings non publiés dans les pages lues. La page `rate-limits` ne donne que la ligne « Gemini Decision 1 ». En-têtes de quota non documentés dans la page lue. **À confirmer par le probe M0b.**
- **Carte bancaire (Gemini) :** non demandée pour créer la clé ; projets importés possiblement à vérifier pour le gratuit.
- **Usage par projet public** : non vérifié pour Gemini. Vercel Hobby est réservé au non commercial.
- **Gemini et données :** le palier gratuit autorise l'usage des données pour améliorer les produits. Point à trancher avant d'envoyer des contenus de corpus.
- **Français du modèle fastembed :** non confirmé sur la fiche lue.
- **Rétention par défaut des artefacts GitHub :** non trouvée.
- **Fenêtre de contexte Gemini :** seuls les Gemini 4 l'indiquent (1 M tokens). Pour `gemini-3.1-flash-lite`, à lire sur sa page modèle.
- **Comportement 429, latence, poids de l'environnement GitHub Actions :** à mesurer dans M0b et dans Actions. Aucune valeur inventée.
- **Poids du venv fastembed :** 147 Mo avant téléchargement, 155 Mo après. La hausse de 8 Mo n'est pas expliquée.
- **Dates de mise à jour :** Vercel Hobby et conditions d'usage dans les pages lues ; la date de la page GitHub n'est pas indiquée.

## 6. Fiche des clés (T5)

Aucune clé créée ni demandée.

| Fournisseur | URL de création | Carte bancaire | Secret GitHub |
|---|---|---|---|
| xAI | https://console.x.ai/team/default/api-keys (page API Keys, lue le 2026-11-27) | Non lue (voir section 5) | `XAI_API_KEY` (variable citée dans le quickstart : `export XAI_API_KEY=...`) |
| Gemini | https://aistudio.google.com/apikey | Non demandée pour créer la clé ; projets importés possiblement à vérifier pour le gratuit | `GEMINI_API_KEY` (ou `GOOGLE_API_KEY`, prioritaire si les deux sont définies) |

## 7. Configuration de fournisseur (M0b)

Valeurs à changer quand on change de fournisseur :

| Valeur | Agent (xAI) | Juge (Gemini) |
|---|---|---|
| Identifiant de modèle | `grok-4.3` (provisoire) | `gemini-3.1-flash-lite` |
| URL de base | `https://api.x.ai/v1` (exemples de code, lus le 2026-11-27) | Non vérifiée |
| Compatibilité SDK OpenAI | Non affirmée en toutes lettres ; exemples avec le SDK OpenAI | Non vérifiée |
| Nom du secret | `XAI_API_KEY` | `GEMINI_API_KEY` |
| Requêtes par minute (gratuit) | Non publié (RPS T0 : 37) | Non publié |
| Requêtes par jour (gratuit) | Non publié | Non publié |
