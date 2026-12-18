# Stack Context Lab : choix proposés et preuves

**Statut :** rôles validés par Mathis le 2026-11-28 (option D : agent Gemini 3.1 Flash Lite, juge Gemma 4 31B, 0 $). Les identifiants de modèles et le comportement réel restent à vérifier par le probe M0b.
**Date de lecture des sources :** 2026-11-27 (date de la session). Les chiffres marqués « mesuré » viennent d'installations ou de téléchargements réels ; les autres viennent des pages officielles citées.
**Règle :** « Non publié » signifie que la page officielle lue ne donne pas la valeur. Rien n'est déduit de mémoire.
**Mise à jour M0a2 :** Groq est inaccessible pour Mathis (2026-11-27). L'agent passe à xAI, avec l'exception de `CLAUDE.md` à la règle « coût zéro » : crédit prépayé de 5 $.

## 1. Tableau de décision

| Brique | Choix proposé | Raison | Limites gratuites relevées (unité, modèle) | Poids mesuré (Mo) | Source (URL) | Date de lecture |
|---|---|---|---|---|---|---|
| LLM agent | Gemini `gemini-3.5-flash-lite` (repli `gemini-3.1-flash-lite`, décision 03/12) | Gratuit, 500 requêtes/jour, contexte 1 048 576 jetons (liste de l'API, 2026-11-27). Bascule depuis 3.1 suite aux 503 de saturation du 03/12 | Console AI Studio (non vérifié pour 3.5, valeurs prudentes reprises de 3.1) : 15 requêtes/min, 250 000 jetons d'entrée/min, 500 requêtes/jour. Palier gratuit : les données servent à améliorer les produits (accepté par Mathis le 2026-11-28) | n/a | Console AI Studio (collée par Mathis) ; https://aistudio.google.com/docs/pricing | 2026-12-03 |
| LLM juge | Gemma 4 26B A4B `gemma-4-26b-a4b-it`, raisonnement coupé (`thinkingLevel: "minimal"`), réessais 8 × 1 s, 25 requêtes/min (retenu le 2026-12-05 ; le 31B est écarté) | Modèle différent et d'une autre famille que l'agent ; quota séparé ; 39 questions notées sur 40 en un run de 11 min, JSON lisible 100 % (run `47538475116`, voir §8) | Console (relevé du 27/11, ligne « Gemma 4 26B, Gemma 4 31B ») : 30 requêtes/min, 16 000 jetons/min, 14 400 requêtes/jour. Environ 1 tentative sur 2 en 503 (mesuré le 05/12). Mêmes conditions sur les données que l'agent | n/a | Console AI Studio (collée par Mathis) ; https://gemma.ai/deployment/gemini-api/ | 2026-12-05 |
| Embeddings | fastembed + `google/embeddinggemma-300m` (768 dimensions, 2 048 tokens) | Local dans Actions, ONNX, sans PyTorch, sans quota d'API, non gated (`onnx-community/embeddinggemma-300m-ONNX`). Licence `gemma` (`https://ai.google.dev/gemma/terms`, politique d'usage interdit incluse, acceptée par Mathis le 02/12). `recall@5` mesuré : 0,650–0,875 | Aucun quota (local dans Actions). Taille modèle : 1,24 Go | venv `fastembed` 147 (mesuré) ; modèle 1,24 Go | https://ai.google.dev/gemma/terms ; https://huggingface.co/onnx-community/embeddinggemma-300m-ONNX ; https://pypi.org/pypi/fastembed/json | 2026-12-02 |
| Base vectorielle | sqlite-vec 0.1.9 | Un seul fichier, aucun serveur, aucune dépendance installée (venv 1 paquet). Ne tire ni pyarrow ni numpy | Sans objet (local) | venv 0,256 (mesuré) | https://pypi.org/project/sqlite-vec/ ; https://pypi.org/pypi/sqlite-vec/json | 2026-11-27 |
| Agent | LangGraph 1.2.24 | Imposé par `CLAUDE.md`. Python ≥ 3.10 (déclaré) | Sans objet | 31 (venv mesuré, 38 paquets) | https://pypi.org/pypi/langgraph/json ; https://pypi.org/project/langgraph/ | 2026-11-27 |
| Site | Astro statique sur Vercel Hobby | Gratuit, aucun appel API à l'exécution (`results.json` seul) | Hobby : Fast Data Transfer 100 Go/mois ; Fast Origin Transfer 10 Go/mois ; 100 déploiements/jour ; 1 000 000 invocations de fonctions/mois. **Usage réservé « personal or non-commercial use »** (conditions Vercel, section 4) | n/a | https://vercel.com/docs/plans/hobby ; https://vercel.com/legal/terms | 2026-11-27 |
| Exécution | GitHub Actions, dépôt public | Runners standard gratuits en dépôt public (formulation officielle : « remains free ») | Job : 6 h max ; workflow : 35 jours max ; cache : 10 Go par dépôt ; concurrence plan Free : 20 jobs ; rétention par défaut des artefacts : **non trouvée** | n/a | https://docs.github.com/en/actions/reference/limits ; https://docs.github.com/en/billing/concepts/product-billing/github-actions | 2026-11-27 |
| Observabilité | Langfuse Cloud EU (`langfuse==5.3.0`, groupe `obs` Actions uniquement) | Visualisation de traces publiques sans appel LLM supplémentaire, licence MIT | Offre Hobby : 50 000 unités par mois, 30 jours de données visibles | 23 (venv mesuré, 13 paquets, hors `.venv` local) | https://langfuse.com/pricing | 2026-12-18 |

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
| Gemini | LLM agent | 300, jusqu'à 800 avec M5 (estimation) | 500 requêtes/jour pour `gemini-3.1-flash-lite` (console) | 300 appels = 60 % du quota quotidien ; 800 appels = 2 jours ; au moins 20 min pour 300 appels à 15 requêtes/min, donc 2 lancements |
| Gemini (Gemma) | LLM juge | 300 (estimation) | 14 400 requêtes/jour, 30 requêtes/min, 16 000 jetons/min pour Gemma 4 31B (console) | 300 appels = 2 % du quota quotidien ; limite par jetons : environ 19 min, donc 2 lancements |
| Gemini | Embeddings (si retenu à la place de fastembed) | 0 à prévoir avec fastembed | Non publié | Sans objet avec fastembed |

**Dépense prévue : 0 $ (option D). Réserve : exception de `CLAUDE.md` (crédit xAI de 5 $, recharge automatique à vérifier par Mathis) si les quotas Gemini deviennent insuffisants.**

### Quotas Gemini lus dans la console AI Studio

Source : console Google AI Studio, page « Limite de débit », niveau sans frais, projet de Mathis. Collée par Mathis le 2026-11-27 (période affichée : du 2026-10-31 au 2026-11-28, UTC-8). **Ce sont des chiffres de son compte, lus dans la console, pas des chiffres de la documentation publique.** Colonnes : requêtes/min (RPM), jetons d'entrée/min (TPM), requêtes/jour (RPD).

| Modèle (nom de la console) | RPM | TPM | RPD |
|---|---|---|---|
| Gemini 3.5 Flash Lite | 15 | 250 000 | 500 |
| Gemini 3.1 Flash Lite | 15 | 250 000 | 500 |
| Gemini 2.5 Flash Lite | 10 | 250 000 | 20 |
| Gemini 2.5 Flash, 3 Flash, 3.6 Flash, 3.8 Flash | 5 | 250 000 | 20 |
| Gemma 4 26B, Gemma 4 31B | 30 | 16 000 | 14 400 |
| Gemini Embedding 1, Gemini Embedding 2 | 100 | 30 000 | 1 000 |
| Gemini 3.1 Pro, 2.5 Pro | 0 | 0 | 0 (indisponibles en gratuit) |

- Les limites sont listées **par modèle** : deux modèles différents ont chacun leur quota.
- Test du 2026-11-27 reconnu dans la console : 1 requête et 8 jetons sur « Gemini 3.5 Flash Lite » (notre appel à `gemini-flash-lite-latest`, donc cet alias pointe vers 3.5 Flash Lite : **inférence**), 1 requête sur « Gemini Embedding 1 » (`gemini-embedding-001`).
- « Gemini Decision 1 » (200 RPM, 10 000 RPD) est classé « API Decisions », pas parmi les modèles de sortie de texte : non utilisable comme LLM.
- Identifiants API de Gemma 4 et de 3.5 Flash Lite : **non vérifiés** (à lire dans la liste de l'API par le probe M0b).

## 3. Rôles (décision de Mathis : option D, 2026-11-28)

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

**D. Agent Gemini 3.1 Flash Lite, juge Gemma 4 31B (RETENUE par Mathis le 2026-11-28).**
- Dépense : 0 $. Quotas lus dans la console : agent 15 requêtes/min et 500 requêtes/jour ; juge 30 requêtes/min, 16 000 jetons/min et 14 400 requêtes/jour. xAI reste en réserve.
- Limites : jusqu'à environ 800 appels d'agent avec M5 (estimation), soit 2 jours de quota ; Gemma 4 non testée par API ; le palier gratuit Gemini autorise Google à réutiliser les données envoyées.

## 4. Alternatives écartées

- **Groq `llama-3.3-70b-versatile`** (ancien agent provisoire) : écarté, « inaccessible pour Mathis le 2026-11-27 ». Travail conservé : fenêtre 131 072 tokens, sortie max 32 768 tokens (https://console.groq.com/docs/models) ; quota gratuit **non publié** ; plan Developer (payant, non compté) pour `openai/gpt-oss-120b` : 30 RPM, 1 000 RPD, 8 000 TPM, 200 000 TPD (https://console.groq.com/docs/rate-limits ; lu le 2026-11-27).
- **Gemini `gemini-2.5-flash`, `gemini-2.5-pro`** : dépréciés sur la page des modèles lue.
- **Gemini `gemini-2.5-flash-lite`** : la même page indique « réservé aux anciens utilisateurs ». Écarté au profit de `gemini-3.1-flash-lite`.
- **Gemini « Gemini Decision 1 »** (200 RPM, 50 000 TPM, 10 000 RPD, gratuit) : la console le classe dans la catégorie « API Decisions », pas parmi les modèles de sortie de texte. Non utilisé.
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
- **Gemini :** quotas lus dans la console du compte de Mathis (section 2), absents des pages publiques lues. Les 3 premières réponses de l'API (test du 2026-11-27) ne contenaient aucun en-tête de quota. En-têtes de quota non documentés dans la page lue. **À confirmer par le probe M0b.**
- **Carte bancaire (Gemini) :** non demandée pour créer la clé ; projets importés possiblement à vérifier pour le gratuit.
- **Usage par projet public** : non vérifié pour Gemini. Vercel Hobby est réservé au non commercial.
- **Gemini et données :** le palier gratuit autorise l'usage des données pour améliorer les produits. Point à trancher avant d'envoyer des contenus de corpus.
- **Longueur lue par le modèle fastembed (vérifié le 2026-12-02) :** `paraphrase-multilingual-MiniLM-L12-v2` ne lit que les **128 premiers tokens** d'un texte (environ 400 à 500 caractères de français), le reste est ignoré. Trois sources concordantes : `sentence_bert_config.json` du modèle (`max_seq_length = 128`), `tokenizer_config.json` de la version ONNX téléchargée par fastembed (`Qdrant/...-onnx-Q`, `max_length = 128`, coupe à droite), code de fastembed 0.9.1 (prend la plus petite limite déclarée). Effet sur nos chunks : voir `docs/specs/spec-m1-rag-pipeline.md` §2 A et la section 9 ci-dessous. Le niveau en français reste à mesurer par le `recall@k` de M1b2.
- **Éviction des caches GitHub Actions (reconfirmée le 2026-12-02) :** GitHub supprime tout cache non consulté depuis plus de 7 jours, et applique une éviction LRU au-delà de 10 Go par dépôt (`docs.github.com`).
- **Rétention par défaut des artefacts GitHub :** non trouvée.
- **Fenêtre de contexte Gemini :** seuls les Gemini 4 l'indiquent (1 M tokens). Pour `gemini-3.1-flash-lite`, à lire sur sa page modèle.
- **Comportement 429 sous charge, poids de l'environnement GitHub Actions :** aucun 429 obtenu au probe du 2026-11-28 (voir section 8) ; le comportement sous charge réelle reste à observer. Poids de l'environnement Actions : non mesuré.
- **Poids du venv fastembed :** 147 Mo avant téléchargement, 155 Mo après. La hausse de 8 Mo n'est pas expliquée.
- **Modèles Option C (mesurés le 2026-12-02 dans Actions) :** `google/embeddinggemma-300m` (1,24 Go, 768 dim, 2 048 tokens) : run `46934188979`, 99 s au total pour 660 textes, `recall@5` du modèle seul 0,650 à 0,875 selon la variante ; retenu par la décision A de Mathis (branché dans le code par M1b4, commit `718708e`). `intfloat/multilingual-e5-large` (2,24 Go, 1 024 dim, 512 tokens) : run `46934421970` annulé à la limite de 15 minutes (tests réels 7 min 39 s), non mesuré. **Licence de `gemma` :** « gemma », acceptée par Mathis le 02/12 ; conditions non relues par l'IA, à relire avant publication du dépôt.
- **Dates de mise à jour :** Vercel Hobby et conditions d'usage dans les pages lues ; la date de la page GitHub n'est pas indiquée.

## 6. Fiche des clés (T5)

Aucune clé créée ni demandée.

| Fournisseur | URL de création | Carte bancaire | Secret GitHub |
|---|---|---|---|
| xAI | https://console.x.ai/team/default/api-keys (page API Keys, lue le 2026-11-27) | Non lue (voir section 5) | (réserve : aucun secret à créer pour l'option D) `XAI_API_KEY` (variable citée dans le quickstart : `export XAI_API_KEY=...`) |
| Gemini | https://aistudio.google.com/apikey | Non demandée pour créer la clé ; projets importés possiblement à vérifier pour le gratuit | `GEMINI_API_KEY` (ou `GOOGLE_API_KEY`, prioritaire si les deux sont définies) |

## 7. Configuration de fournisseur (M0b)

Valeurs à changer quand on change de fournisseur ou de modèle (option D : un seul fournisseur, une seule clé, deux modèles) :

| Valeur | Agent | Juge |
|---|---|---|
| Identifiant de modèle | `gemini-3.5-flash-lite` (repli manuel : `gemini-3.1-flash-lite`) | Gemma 4 31B, identifiant exact à lire dans la liste de l'API (probe M0b) |
| URL de base | `https://generativelanguage.googleapis.com/v1beta` (validée par le test réussi du 2026-11-27 ; non lue dans la documentation officielle) | idem |
| Nom du secret | `GEMINI_API_KEY` | `GEMINI_API_KEY` |
| Requêtes par minute | 15 (non vérifié pour 3.5, valeur prudente reprise de 3.1) | 30 (console) |
| Requêtes par jour | 500 (non vérifié pour 3.5, valeur prudente reprise de 3.1) | 14 400 (console) |
| Jetons d'entrée par minute | 250 000 (console) | 16 000 (console) |

Réserve (non sondée par M0b) : xAI `grok-4.3`, `XAI_API_KEY`, `https://api.x.ai/v1` (voir sections 1 et 6).

## 8. Mesures du probe (run GitHub Actions 46195582735, 2026-11-28)

Source : `results/quota-probe.json` (sonde `lab/quota_probe.py`, 20 appels par modèle, 15 espacés puis 5 en rafale, prompt d'un mot). Appels réellement consommés : 40 générations (20 par modèle) + 1 liste des modèles, soit 41, sans réessai (aucun 429).

| Modèle | Statuts HTTP | 429 | Latence médiane | Latence max | En-têtes de quota reçus |
|---|---|---|---|---|---|
| Agent `gemini-3.1-flash-lite` | 20 × 200 | 0 | 498 ms | 2 835 ms | aucun |
| Juge `gemma-4-31b-it` | 10 × 200, 10 × 503 | 0 | 19 609 ms | 59 367 ms | aucun |

- **Identifiant du juge confirmé** : `gemma-4-31b-it` est dans la liste de l'API et supporte `generateContent`.
- **Gemma instable** : 10 appels sur 20 en 503 (service indisponible), dont 7 sur 15 espacés et 3 sur 5 en rafale ; latences de 0,2 s à 59 s. Une mesure unique : à refaire plus tard et comparer (décision de Mathis, 2026-11-28). Tant que les 503 persistent, le juge n'est pas utilisable sans réessais.
- **Tokens de raisonnement** : Gemma en consomme (13 sur 22 pour une réponse d'un mot), à compter dans la limite de 16 000 jetons/min.
- **Aucun 429**, y compris sur la rafale de l'agent : la limite de 15 requêtes/min de la console n'a pas été atteinte avec 5 appels. Les limites quotidiennes (500 et 14 400) ne sont pas mesurables avec 20 appels.
- **Aucun en-tête de quota** dans les réponses : le suivi du quota devra être fait côté client.
- **Aucune contradiction** avec les limites lues dans la console.

### Re-mesure du 2026-12-03 (run `47151569616`, sonde `quota-probe.yml` depuis `main`, mêmes 41 appels qu'au 28/11)

- Agent `gemini-3.1-flash-lite` : **20 appels sur 20 en HTTP 503** (15 espacés, 5 en rafale), 0 réponse 200, 0 erreur 429, 0 compteur de tokens. Le 28/11 : 20 sur 20 en 200, avec le même prompt d'un mot. La différence ne vient donc pas de la forme de la requête de l'agent M2. Cause côté service ou compte : **non prouvée** (la sonde ne garde pas le corps des réponses d'erreur).
- Juge `gemma-4-31b-it` : 14 appels sur 20 en 503, 6 en 200 (le 28/11 : 10 sur 20 en 503).
- Conséquence : les tests réels de M2 (runs `47145869826`, deux tentatives) ont échoué pour cette raison. Un client qui réessaie ne suffit pas si le 503 dure.

- **Cause lue le 2026-12-03 (run `47154778383`, branche jetable `probe-35`, 3 appels de génération + 1 liste) :** `gemini-3.1-flash-lite` répond 503, `status: UNAVAILABLE`, message de l'API : « This model is currently experiencing high demand. Spikes in demand are usually temporary. Please try again later. » Au même moment `gemini-3.5-flash-lite` répond 200 deux fois sur 2 (prompt d'un mot, 8 tokens d'entrée, 1 de sortie, `usageMetadata` présent, `serviceTier: standard`). L'identifiant `gemini-3.5-flash-lite` existe dans la liste de l'API et supporte `generateContent`. Le 503 vient donc d'une saturation du modèle 3.1, pas de notre requête ni de la clé. La durée de la saturation est inconnue.

### Mesures agent du 2026-12-04 (runs `47364954082` puis reprise `47367871608`, `gemini-3.5-flash-lite`)

- 40 questions sur 40 terminées en 2 lancements (le premier arrêté proprement à 13 min, code 3). 139 appels réels, 0 erreur finale (`errors.jsonl` vide), aucun 503 observé.
- Tokens : 230 563 en entrée, 6 550 en sortie. Prompt médian 2 345 tokens (max 4 485), contre `ESTIMATED_TOKENS_PER_CALL = 3500` : l'estimation reste prudente.
- Rythme observé : environ 10 s par appel pour une pause imposée de 4 s (15 requêtes/min). Latence et réessais non tracés : à mesurer avant d'en tirer une conclusion.
- Quotas de `gemini-3.5-flash-lite` : non lus dans la console (valeurs du 3.1 reprises par prudence).

### Mesures juge du 2026-12-04 au 2026-12-05 (sonde `judge-probe.yml`, 40 réponses M2)

- `gemma-4-31b-it` : 12 questions notées sur 40 en 2 lancements (runs `47394168571` et `47399745046`), 64 % puis 86 % de tentatives en 503 ; une réponse épuise 1 024 tokens de sortie en raisonnement sans écrire de JSON. Écarté.
- `gemma-4-26b-it` : 404 (identifiant faux). Identifiant officiel : `gemma-4-26b-a4b-it` (https://gemma.ai/deployment/gemini-api/).
- `gemma-4-26b-a4b-it` avec raisonnement : 15 sur 40 en un lancement, 503 renvoyés en 0,17 s médian, 13,6 s médian par réponse réussie, environ 509 tokens de raisonnement par note.
- `gemma-4-26b-a4b-it` avec `thinkingLevel: "minimal"` et réessais 8 × 1 s (run `47538475116`) : 39 sur 40, 1,6 s médian par réponse réussie, 44 tentatives sur 84 en 503, 0 token de raisonnement, environ 10 600 tokens au total. Retenu comme juge.

## 9. Leçons de méthode (à vérifier dans tout projet RAG)

Erreurs commises ici et rattrapées, gardées comme liste de contrôle pour un prochain projet du même type.

- **Longueur maximale lue par le modèle d'embeddings, à comparer à la taille des chunks avant toute comparaison de tailles.** Le modèle a été choisi en M0 sur sa licence, son poids et l'absence de PyTorch, sans lire sa limite d'entrée (128 tokens). M1 prévoyait des chunks jusqu'à 1 600 caractères (environ 410 tokens médians). Sans correction, `fixed-1600` aurait eu 44 ancres sur 55 invisibles pour la recherche, et la comparaison des tailles aurait été faussée d'avance. Détecté le 2026-12-02 par une sonde du découpeur en tokens, avant tout calcul de vecteurs : coût nul. Où lire la limite : `max_seq_length` (`sentence_bert_config.json`) et `max_length` / `model_max_length` (`tokenizer_config.json`) ; retenir la plus petite valeur.
- **Vérifier que le découpeur utilisé pour fenêtrer est bien celui du modèle, et poser un garde-fou sur la longueur.** Le premier run Actions (`46906834899`) a fenêtré par mots (`s.split()`), produisant 903 fenêtres d'environ 250 tokens dont le modèle tronquait la seconde moitié. Un test avec `FakeEmbedder` ne détecte pas cette dérive car il n'a ni tokenizer ni limite de tokens. Toujours brancher le tokenizer réel du modèle (sans troncature pour compter, 126 tokens utiles + 2 spéciaux), tracer l'unité (`window_unit`) dans les résultats, et lever une erreur si un texte dépasse la limite du modèle.
- **Une propriété sur des tokens se prouve par un test sur toutes les données avec le vrai modèle, jamais par un échantillon ni un `skipif`.** Un échantillon de 3 chunks avec `skipif` silencieux a laissé passer des fenêtres à 129 tokens après retokenisation (`fixed-1600` : 23/263). Les tests réels doivent couvrir tous les chunks et toutes les ancres, sous interrupteur strict (`REAL_MODEL_TESTS=1` échoue à la collecte si le composant manque).
- **`actions/cache@v4` n'enregistre le cache qu'à la fin d'un job réussi.** Un run annulé ou arrêté en échec perd tout le cache calculé (constaté sur `e5` `46934421970`). Pour permettre la reprise sans perte (contrainte 4), séparer `actions/cache/restore@v4` (avec `restore-keys`) et `actions/cache/save@v4` (`if: ${{ always() }}`, clé suffixée `${{ github.run_id }}`), avec sauvegarde atomique après chaque lot et arrêt propre (`--deadline-seconds`, code 3) avant la coupure à 15 minutes.
- **Un client d'API se conçoit à partir de la liste des codes d'erreur de l'API, pas du seul 429.** Le client LLM de M2 réessayait uniquement sur 429 (logique réutilisée de `lab/quota_probe.py`). Au premier test réel dans Actions (run `47145869826`, 03/12), le premier appel à `gemini-3.1-flash-lite` a reçu HTTP 503 : aucun réessai, exception, run entier interrompu. L'indice existait déjà dans ce fichier (§8 : 10 appels sur 20 en 503 pour Gemma, même API) et le ticket n'en a pas tenu compte. Avant d'écrire un client d'API : (1) lire la doc des codes d'erreur et classer chaque code en « réessayer avec attente » (429, 500, 502, 503, 504), « ne jamais réessayer » (400, 401, 403, 404) ou « inconnu, arrêt propre » ; (2) borner les réessais et les compter dans le budget d'appels ; (3) écrire un test local par classe de code avec un faux transport (503 puis 200 ; 503 toujours ; 401) ; (4) décider ce que devient une question qui échoue définitivement sans perdre le reste du run. Une hypothèse « seul le 429 existe » se prouve ou se teste, elle ne se suppose pas. Implémenté et couvert par les 13 tests de M2-fix2 (03/12) : `LLMCallError`, `errors.jsonl`, arrêt code 4 après 3 échecs consécutifs ou erreur fatale.
- **Avant de déclarer « saturé » un modèle gratuit, mesurer où passe le temps d'un run.** Le juge Gemma 26B semblait inutilisable (15 notes sur 40 en 11 min, 65 % de 503). Le journal par tentative a montré que les 503 revenaient en 0,17 s : le temps partait dans les attentes avant réessai (5 à 40 s) et dans le raisonnement du modèle (environ 509 tokens par note). Raisonnement coupé et réessais à 1 s : 39 notes sur 40 au run suivant (05/12), sans changer de fournisseur. Toujours journaliser statut et latence de chaque tentative, réessais compris.
- **Classer aussi le statut 0 (erreur réseau / délai HTTP) comme transitoire avec un compteur séparé.** Un délai de 60 s sur Gemini/Gemma (q03 au run `47538475116`) produisait un statut `0` classé « inconnue » sans réessai ; le réessayer au plus 2 fois (`MAX_NETWORK_RETRIES = 2`, distinct du compteur HTTP 503/429) évite la perte d'une question isolée sans prolonger indéfiniment le run.
