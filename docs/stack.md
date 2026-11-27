# Stack Context Lab : choix proposés et preuves

**Statut :** brouillon proposé à Mathis, non validé. Les choix ne sont pas décidés ici.
**Date de lecture des sources :** 2026-11-27 (date de la session). Les chiffres marqués « mesuré » viennent d'installations ou de téléchargements réels ; les autres viennent des pages officielles citées.
**Règle :** « Non publié » signifie que la page officielle lue ne donne pas la valeur. Rien n'est déduit de mémoire.

## 1. Tableau de décision

| Brique | Choix proposé | Raison | Limites gratuites relevées (unité, modèle) | Poids mesuré (Mo) | Source (URL) | Date de lecture |
|---|---|---|---|---|---|---|
| LLM agent | Groq `llama-3.3-70b-versatile` (provisoire) | Modèle de production listé par Groq ; fenêtre 131 072 tokens ; sortie max 32 768 tokens | Quota gratuit : **non publié** dans les pages lues. Référence plan Developer (pas le gratuit), ligne `openai/gpt-oss-120b` : 30 RPM, 1 000 RPD, 8 000 TPM, 200 000 TPD. Ligne `llama-3.3-70b-versatile` absente de ce tableau | n/a | https://console.groq.com/docs/rate-limits ; https://console.groq.com/docs/models | 2026-11-27 |
| LLM juge | Gemini `gemini-3.1-flash-lite` | Fournisseur différent de l'agent (évite qu'un modèle se juge lui-même). Listé avec entrée et sortie gratuites, non déprécié | Quota RPM/TPM/RPD gratuit : **non publié** pour ce modèle. Palier gratuit : les données servent à améliorer les produits (« Oui ») | n/a | https://aistudio.google.com/docs/pricing ; https://aistudio.google.com/docs/rate-limits | 2026-11-27 |
| Embeddings | fastembed + `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2` (384 dimensions) | Local, ONNX, sans PyTorch, sans quota d'API. Licence apache-2.0. Fiche : « 50 languages » | Aucun quota (local). Modèle téléchargé : 0,22 Go (fastembed) ; cache mesuré 240 Mo. Français : **non confirmé** (liste des langues absente de la fiche lue) | venv fastembed 147 (mesuré, avant modèle) ; cache modèle 240 (mesuré) | https://pypi.org/pypi/fastembed/json ; https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2 | 2026-11-27 |
| Base vectorielle | sqlite-vec 0.1.9 | Un seul fichier, aucun serveur, aucune dépendance installée (venv 1 paquet). Ne tire ni pyarrow ni numpy | Sans objet (local) | venv 0,256 (mesuré) | https://pypi.org/project/sqlite-vec/ ; https://pypi.org/pypi/sqlite-vec/json | 2026-11-27 |
| Agent | LangGraph 1.2.24 | Imposé par `CLAUDE.md`. Python ≥ 3.10 (déclaré) | Sans objet | 31 (venv mesuré, 38 paquets) | https://pypi.org/pypi/langgraph/json ; https://pypi.org/project/langgraph/ | 2026-11-27 |
| Site | Astro statique sur Vercel Hobby | Gratuit, aucun appel API à l'exécution (`results.json` seul) | Hobby : Fast Data Transfer 100 Go/mois ; Fast Origin Transfer 10 Go/mois ; 100 déploiements/jour ; 1 000 000 invocations de fonctions/mois. **Usage réservé « personal or non-commercial use »** (conditions Vercel, section 4) | n/a | https://vercel.com/docs/plans/hobby ; https://vercel.com/legal/terms | 2026-11-27 |
| Exécution | GitHub Actions, dépôt public | Runners standard gratuits en dépôt public (formulation officielle : « remains free ») | Job : 6 h max ; workflow : 35 jours max ; cache : 10 Go par dépôt ; concurrence plan Free : 20 jobs ; rétention par défaut des artefacts : **non trouvée** | n/a | https://docs.github.com/en/actions/reference/limits ; https://docs.github.com/en/billing/concepts/product-billing/github-actions | 2026-11-27 |

## 2. Budget

Estimation de `projet.md` : environ 300 appels, en 3 ou 4 lots. **Estimation, non mesurée.**

| Fournisseur | Usage | Appels prévus | Quota quotidien gratuit relevé | Couverture |
|---|---|---|---|---|
| Groq | LLM agent | 300 (estimation) | Non publié | Non calculable |
| Gemini | LLM juge | 300 (estimation) | Non publié pour `gemini-3.1-flash-lite` | Non calculable |
| Gemini | Embeddings (si retenu à la place de fastembed) | 0 à prévoir avec fastembed | Non publié | Sans objet avec fastembed |

Aucun calcul de couverture n'est possible à partir des sources lues. Le seul chiffre quotidien trouvé (1 000 RPD pour `gpt-oss-120b` chez Groq) figure dans le tableau du **plan Developer**, qui est payant : il ne compte pas pour le gratuit.

## 3. Alternatives écartées

- **Gemini `gemini-2.5-flash`, `gemini-2.5-pro`** : dépréciés sur la page des modèles lue.
- **Gemini `gemini-2.5-flash-lite`** : la même page indique « réservé aux anciens utilisateurs ». Écarté au profit de `gemini-3.1-flash-lite`.
- **Gemini « Gemini Decision 1 »** (200 RPM, 50 000 TPM, 10 000 RPD, gratuit) : seul chiffre gratuit numérique trouvé sur la page des quotas, mais l'identifiant API n'est pas confirmé et le nom n'apparaît pas dans la liste des modèles. Non utilisé.
- **LanceDB 0.41.0** : tire pyarrow 26.0.1 (125 Mo) et numpy 2.5.5 (22 Mo) ; venv 317 Mo (mesuré). Non retenu pour un besoin qui tient dans un fichier SQLite.
- **Gemini `gemini-embedding-2`** (3072 dimensions par défaut, 128 à 3072) : possible, mais quota gratuit non publié dans les pages lues, et appel API ajouté au budget. Gardé en alternative.
- **`multilingual-e5-large`** (fastembed, 1024 dimensions, 2,24 Go) : non retenu à cause du téléchargement. Non mesuré.
- **Troisième fournisseur de LLM** : non recherché. Aucune source officielle lue ne le désigne comme gratuit sans carte.

## 4. Points non vérifiés

- **Quotas gratuits Groq** (RPM, RPD, TPM, TPD) : non publiés dans les pages lues (`rate-limits`, `billing-faqs`). Les seuls chiffres lus sont ceux du plan Developer.
- **Quotas gratuits Gemini** pour les modèles texte et pour les embeddings : non publiés dans les pages lues. La page `rate-limits` ne donne que la ligne « Gemini Decision 1 ».
- **En-têtes de quota** : Groq les documente (`x-ratelimit-*`, lu). Gemini : non documentés dans la page lue. **À confirmer par le probe M0b** pour les deux.
- **Carte bancaire** : non mentionnée pour créer une clé Groq. Non mentionnée pour Gemini, mais les projets importés peuvent devoir être vérifiés avant le gratuit.
- **Usage par projet public** : non vérifié pour Groq et Gemini. Vercel Hobby est réservé au non commercial.
- **Gemini et données** : le palier gratuit autorise l'usage des données pour améliorer les produits. Point à trancher avant d'envoyer des contenus de corpus.
- **Français du modèle fastembed** : non confirmé sur la fiche lue.
- **Rétention par défaut des artefacts GitHub** : non trouvée.
- **Fenêtre de contexte Gemini** : seuls les Gemini 4 l'indiquent (1 M tokens). Pour `gemini-3.1-flash-lite`, à lire sur sa page modèle.
- **URL de base des API** (Groq, Gemini) : non lues.
- **Comportement 429, latence, poids de l'environnement GitHub Actions** : à mesurer dans M0b et dans Actions. Aucune valeur inventée.
- **Poids du venv fastembed** : 147 Mo avant téléchargement, 155 Mo après. La hausse de 8 Mo n'est pas expliquée.
- **Dates de mise à jour** : Vercel Hobby et conditions d'usage dans les pages lues ; la date de la page GitHub n'est pas indiquée.

## 5. Fiche des clés (T5)

Aucune clé créée ni demandée.

| Fournisseur | URL de création | Carte bancaire | Secret GitHub |
|---|---|---|---|
| Groq | https://console.groq.com/keys (lien relatif `/keys` sur la page quickstart) | Non mentionnée | `GROQ_API_KEY` (variable citée dans la page quickstart) |
| Gemini | https://aistudio.google.com/apikey | Non demandée pour créer la clé ; projets importés possiblement à vérifier pour le gratuit | `GEMINI_API_KEY` (ou `GOOGLE_API_KEY`, prioritaire si les deux sont définies) |

## 6. Configuration de fournisseur (M0b)

Valeurs à changer quand on change de fournisseur :

| Valeur | Agent (Groq) | Juge (Gemini) |
|---|---|---|
| Identifiant de modèle | `llama-3.3-70b-versatile` | `gemini-3.1-flash-lite` |
| URL de base | Non vérifiée | Non vérifiée |
| Nom du secret | `GROQ_API_KEY` | `GEMINI_API_KEY` |
| Requêtes par minute (gratuit) | Non publié | Non publié |
| Requêtes par jour (gratuit) | Non publié | Non publié |
