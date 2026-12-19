# Spécification M6 — Site statique & observabilité

## 0. Langfuse (sonde LF0)

**But :** vérifier, avant d'écrire l'exporteur complet, l'envoi d'une trace d'agent déjà enregistrée vers Langfuse Cloud (projet EU) sans aucun appel au LLM, avec observation `generation`, score du juge, statut public et relecture par l'API.

### Hypothèses et preuves

• **H1 (SDK `langfuse==5.3.0`, licence MIT, Python `>=3.11,<4`) :** `Langfuse(public_key=..., secret_key=..., base_url=...)` ; `start_observation(*, name, as_type="generation", input, output, metadata, model, usage_details, ...)` ; sur l'observation : `score_trace(*, name, value, data_type, comment)`, `set_trace_as_public()`, `end()` ; `propagate_attributes(*, trace_name, tags, metadata, ...)` ; `get_trace_url(*, trace_id)`, `auth_check()`, `flush()` ; relecture via `api.observations.get_many(trace_id=...)` et `api.scores.get_many(...)`. Preuve unitaire : `test_langfuse_probe_construit_trace` (`FakeClient`, `check.sh`) ; preuve réelle : run Actions `langfuse-probe.yml`.

• **H2 (dates) :** le SDK ne fixe pas la date de début d'une observation et nos traces d'agent ne portent pas d'horodatage (`from_cache, node, parse_error, prompt, qid, response, segments, sources_invalides, usage`). Les traces apparaissent à la date de l'export ; l'identifiant du run d'origine est placé dans `metadata.run_agent`.

• **H3 (coût) :** offre Hobby (lue le 18/12) : 50 000 unités par mois, 30 jours de données visibles (trace, observation et score comptent chacun pour 1 unité ; la sonde consomme environ 3 unités).

• **H4 (poids) :** `langfuse==5.3.0` (23 Mo, 13 paquets) est isolé dans le groupe `obs` de `pyproject.toml`, installé uniquement dans Actions (`--group obs`), sans modifier le `.venv` local (75 Mo). Couvert par `test_obs_hors_sync_local`.

• **H5 (secrets) :** `LANGFUSE_PUBLIC_KEY` et `LANGFUSE_SECRET_KEY` sont injectés uniquement dans l'`env` du pas de sonde du workflow ; `LANGFUSE_BASE_URL=https://cloud.langfuse.com` (EU) est en clair. Couvert par `test_workflow_langfuse_probe`.

• **H6 (délai d'ingestion) :** inconnu avant exécution réelle ; la relecture réessaie jusqu'à 12 fois espacées de 10 s (`verifier_relecture`). Couvert par `test_langfuse_probe_relecture_reessaie`.

### Fichiers et tests

• `pyproject.toml` (`[dependency-groups] obs = ["langfuse==5.3.0"]`), `uv.lock`.

• `lab/langfuse_probe.py` : `charger_trace_agent`, `envoyer_trace`, `verifier_relecture`, `main` (lit `tests/fixtures/m3-traces-mini/m09-5.json` et la note `m09` de `data/eval/judge-m3-notes.jsonl`, écrit `results/langfuse-probe/summary.json`). Import `langfuse` strictement hors niveau module.

• `.github/workflows/langfuse-probe.yml` : `workflow_dispatch` seul, `permissions: contents: read`, `timeout-minutes: 10`, `uv sync --group dev --group obs`, artefact `langfuse-probe` (`if: always()`), aucun cache.

• Tests (`check.sh`, sans réseau ni paquet `langfuse`) : `test_langfuse_probe_construit_trace`, `test_langfuse_probe_relecture_reessaie`, `test_langfuse_probe_trace_invalide`, `test_obs_hors_sync_local` (`tests/test_langfuse_probe.py`) et `test_workflow_langfuse_probe` (`tests/test_workflow_langfuse_probe.py`).

> **Note de clôture LF0 (run `50293678494`) :** la sonde a validé l'envoi vers Langfuse Cloud EU ; la relecture automatique par l'API du script était fausse (le téléchargement manuel de la trace a montré `usageDetails` `{"input": 4677, "output": 66}` et le score catégoriel `juge = faux`), aussi la boucle de relecture n'est pas reprise dans LF1.

## 1. Export Langfuse (LF1)

**But :** envoyer vers Langfuse Cloud (projet EU) les 150 traces des 5 runs appariés de M5 (30 questions × 5 runs), sans aucun appel au LLM ni modification de `data/` ou `agent/`, afin d'obtenir une trace publique par question et par run avec ses générations, tokens, étiquettes par politique et note du juge.

**Règle d'exploitation — un seul envoi :** LF1 ne doit être lancé avec `envoyer=true` qu'**une seule fois** (après accord de Mathis). Bien que `trace_id` soit déterministe (`seed="context-lab-{run_id}-{qid}"`), relancer l'export crée des doublons d'observations sur la même trace.

### Runs exportés

| Run | Politique | Artefact | Notes du juge (`data/eval/`) |
| --- | --- | --- | --- |
| `48791250354` | `aucune` | `agent-run-results-m3` | `judge-m5d-ref-notes.jsonl` |
| `48514512376` | `evaluer-m5` | `agent-run-results-m3-evaluer-m5` | `judge-m5d-notes.jsonl` |
| `49628970257` | `aucune` | `agent-run-results-m3` | `judge-m5e-ref-notes.jsonl` |
| `49625494974` | `fusion` | `agent-run-results-m3-fusion` | `judge-m5e-notes.jsonl` |
| `49840083262` | `fusion-2` | `agent-run-results-m3-fusion-2` | `judge-m5e2-notes.jsonl` |

### Hypothèses et preuves

• **H1 (artefacts disponibles) :** mesuré via `gh api`, les 5 artefacts pèsent de 243 à 407 Ko et expirent entre le 2027-03-10 et le 2027-03-16. Téléchargés dans Actions par `gh run download <id> -n <nom> -D artefacts/<id>`.

• **H2 (reprise des tokens en cache — empreinte `sha256(prompt + "\\x00" + response)`) :** un même prompt envoyé en direct dans plusieurs runs (caches séparés par branche) a produit des réponses différentes, donc des `output_tokens` différents (26 conflits sur les 5 artefacts avec la clé `sha256(prompt)` seule). Avec l'empreinte `sha256(prompt + "\\x00" + response)` sur les 5 runs (113, 108, 112, 78 et 96 traces ; dont 69, 0, 30, 0 et 76 appels avec `usage: null`) : 0 conflit et 0 trace en cache sans origine. Totaux de `prompt_tokens` attendus inchangés (`272 813` / `234 699` / `274 025` / `154 202` / `208 083`), car les `prompt_tokens` d'un même prompt ne diffèrent jamais. Couvert par `test_export_totaux_reels` (interrupteur strict dans Actions), `test_export_refuse_origine_absente`, `test_export_refuse_conflit_tokens` et `test_export_meme_prompt_reponses_differentes`.

• **H3 (ordre des appels) :** `answers.jsonl` fournit `trace_ids` dans l'ordre exact d'exécution ; `preparer_run` suit cette liste sans trier les fichiers. Couvert par `test_export_prepare_fixture`.

• **H4 (notes du juge) :** chaque fichier de notes contient 30 lignes toutes dotées d'une `note` non nulle (`qid, note, justification, texte_brut, from_cache`). `preparer_run` lève `ValueError` si une note manque.

• **H5 (SDK `langfuse==5.3.0`) :** éprouvé par le run sonde `50293678494`. Utilise `create_trace_id(seed=...)`, `propagate_attributes(trace_name, session_id, tags, metadata)`, `start_as_current_observation(trace_context, name="agent", as_type="agent", ...)`, `racine.start_observation(..., as_type="generation", model=AGENT_LLM["model"], usage_details, metadata)` suivi de `.end()`, puis `score_trace(name="juge", value, data_type="CATEGORICAL", comment)` et `set_trace_as_public()`. Le fait que `set_trace_as_public()` suffise seul sera vérifié sur une trace après l'export. Couvert par `test_export_question_fakeclient` et `test_export_sans_envoyer_aucun_import`.

• **H6 (coût) :** 1 trace + 1 racine + 1 score par question + 1 observation par appel = `150 + 150 + 507 + 150 = 957` unités sur les 50 000 du mois (offre Hobby). Affiché avant tout envoi. Couvert par `test_export_plan_unites`.

### Fichiers et tests

• `lab/langfuse_export.py` : `RUNS`, `indexer_tokens`, `preparer_run`, `preparer_tous_runs`, `plan_unites`, `exporter_question`, `main` (`--artefacts`, `--envoyer`, écrit `results/langfuse-export/summary.json`). `import langfuse` strictement limité à `main()`.

• `.github/workflows/langfuse-export.yml` : `workflow_dispatch` avec booléen `envoyer` (défaut `false`), `permissions: contents: read, actions: read`, `timeout-minutes: 15`, `uv sync --group dev --group obs`, téléchargement des 5 artefacts via `GH_TOKEN`, vérification `LANGFUSE_EXPORT_DIR=artefacts`, export conditionnel avec secrets bornés au seul pas d'export, artefact `langfuse-export` (`if: always()`), aucun cache.

• Tests (`tests/test_langfuse_export.py`, `tests/test_workflow_langfuse_export.py`) : `test_export_prepare_fixture`, `test_export_refuse_origine_absente`, `test_export_refuse_conflit_tokens`, `test_export_meme_prompt_reponses_differentes`, `test_export_question_fakeclient`, `test_export_plan_unites`, `test_export_sans_envoyer_aucun_import`, `test_export_totaux_reels` (interrupteur strict sur `LANGFUSE_EXPORT_DIR`) et `test_workflow_langfuse_export`.

### Résultat de l'export (18/12)

• **Run à blanc `50300512918` (`envoyer=false`) :** vert. Les 8 tests de `tests/test_langfuse_export.py` passent dans Actions, dont `test_export_totaux_reels` sur les 5 artefacts téléchargés. Plan : 957 unités, totaux de `prompt_tokens` égaux à H2.

• **Envoi réel `50300681723` (`envoyer=true`, une seule fois) :** vert. 150 traces envoyées (5 runs × 30 questions), 0 appel LLM. Les `trace_id` et URL sont dans l'artefact `langfuse-export` (`summary.json`, clé `traces[run][qid]`).

• **Partage public (H5 vérifiée) :** `set_trace_as_public()` suffit. Mathis a ouvert la trace `fusion-2` / `m16` (`dcbc336a9d2904f87e906b98a5d4074d`) en navigation privée, sans compte. Toutes les traces exportées sont donc consultables par lien public.

• **Points d'attention pour le site :** Langfuse affiche un coût théorique (tarif payant de Gemini), alors que le projet tourne sur l'offre gratuite. L'offre Hobby ne montre que les 30 derniers jours de données, d'où les captures d'écran à prendre avant le 17/01/2027. Ne pas relancer l'envoi (doublons d'observations).

## 2. Concept du site (validé par Mathis le 19/12)

**Forme :** une page unique (Astro statique, Vercel Hobby) qui lit `results.json` seul, sans appel API. Projet présenté comme une recherche. Titre : « ContextLab : mesurer ce qui sert vraiment dans le contexte d'un agent RAG » (`<title>` « ContextLab — mesurer ce qui sert dans le contexte d'un agent RAG »). Public : recruteurs (haut de page court, 2 définitions : « agent RAG », « token ») et ingénieurs (méthode, traces).

### Les 6 écrans

• **Écran 1, Le projet (« Le projet : un agent et son banc d'essai ») :** en-tête `ContextLab`, bloc `.texte-projet` (version technique par défaut et bouton `T` « Version non-tech » interpolant `results.projet` sans gras), 2 définitions (« Agent RAG », « Token ») et schéma animé `.schema-projet` en 4 pas sur une question démo réelle (`qidDemo` choisie au build comme celle ayant le plus de retraits).

• **Écran 2, Résultats (« Trois façons d'alléger l'agent, comparées ») :** sous-titre « Moins de contexte, même qualité ? », grille `.grille-resultats` à 2 colonnes dès `1100 px` (3 cartes politiques empilées à gauche : `evaluer-m5` −14,0 % / 28/30, `fusion` −43,7 % / 25/30, `fusion-2` −24,1 % / 28/30 ; graphique qualité / tokens à droite) et pied `.pied-resultats` (« Voir la preuve ↓ » vers `#ecran-5`).

• **Écran 3, « Beaucoup de chunks ne changent rien » :** barre horizontale des 187 retraits de chunk testés en M4 (44 `chunk_id` distincts) groupés en 38 utiles (`15 141` tokens, 20,3 %), 144 neutres (`57 461` tokens, 77,0 %) et 5 gênants (`2 049` tokens, 2,7 %), avec bouton « Retirer les neutres » (touche `N`) ne laissant que 23,0 % des tokens testés et avertissement « Mesuré un chunk à la fois ».

• **Écran 4, « Ce que chaque méthode fait perdre » :** 3 fiches `.carte.fiche-methode` (sans `cadre-coins`), mécanisme en une phrase, mini-schéma de l'agent (`evaluer-m5` avec filtre « tri des extraits », `fusion` « 1 appel en moins », `fusion-2` « à partir du 2e tour »), bilan baisses/hausses sur 30 questions et liste mesurée des changements avec liens vers les traces publiques Langfuse (`evaluer-m5` : 2 baisses `m13`/`m25`, `fusion` : 4 baisses `m16`/`m19`/`m20`/`m25` + 1 hausse `m07`, `fusion-2` : 1 baisse `m25` + 1 hausse `m07`).

• **Écran 5, « Les preuves, question par question » :** grille 30 questions × 5 runs, case colorée par la note du juge, clic vers la trace publique Langfuse (150 traces de LF1).

• **Écran 6, « Méthode et limites » :** juge calibré (accord `0,949`, kappa `0,809` en M2), bruit M4b, 30 questions seulement, coût Langfuse théorique vs coût réel nul, pistes écartées.

### Décisions en suspens

• **Direction artistique :** Mathis la cherche (19/12). Aucun ticket de mise en forme avant.

• **Brique données :** script déterministe sans appel API produisant `results.json` depuis `data/eval/*.jsonl` et `summary.json` de l'export LF1 (URL des traces). Ticket indépendant de la D.A, à écrire sur accord de Mathis.

• **Captures Langfuse :** 3 (1 par fiche) + 1 trace détaillée, avant le 17/01/2027 ; qui les prend reste à trancher.

• **Nom du projet :** à trancher (titre, URL Vercel, dépôt public).

## 3. Direction artistique (validée par Mathis le 19/12, inspirée du site Langfuse)

**Style :** néo-brutaliste minimaliste (lecture du mot dicté « maoïste », à confirmer par Mathis). Le site doit être moderne, très visuel, jamais une colonne de texte centré qui défile ; chaque idée abstraite devient un schéma animé.

• **Palette (règle « un sens par couleur », 19/12 soir) :** fond blanc cassé, texte noir, surlignage jaune tracé à la main sur titres et chiffres clés (le jaune ne code plus aucune donnée). Couleurs du drapeau de la Martinique : vert `#12a36b` = bon (juste, utile, hausse), rouge `#e5352b` = mauvais (faux, gênant, baisse), gris `#c4c4be` = neutre. Les 3 méthodes n'ont plus de couleur propre : marqueur noir ● « Le tri », ■ « Le raccourci », ◆ « Le raccourci prudent » (cartes, points du graphique, fiches, lignes de l'écran 5). Notes du juge : ✓ vert plein (juste), ~ vert hachuré (partiel), ✕ rouge plein (faux), en plus de la couleur (daltonisme). Raison : l'audit UX a relevé des fiches « Le raccourci » à liseré vert contenant des baisses rouges.

• **Typographie et cadres :** grande sans-serif libre (type Inter), titres très gros, corps gris foncé. Coins carrés partout (`--rayon: 0`, aucun `border-radius` non nul). Deux familles de cadres coexistent pour essai : la famille `.cadre-coins` (bordure fine 1 px et 4 équerres d'angle épaisses de 18 × 3 px via 8 `linear-gradient`, sans ombre) et la famille épaisse `.carte` (contour noir de 2 px, ombre dure décalée). Boutons, touches, barre de navigation et pastilles gardent leur contour épais à coins carrés.

• **Noms parlants des 3 méthodes et référence :** pour qu'un visiteur comprenne sans jargon, chaque politique reçoit un nom parlant (sans chiffre) en titre principal, suivi d'une phrase de mécanisme (`.mecanisme`), le nom de code technique étant relégué en bas de carte en chasse fixe (`.code-technique`, préfixé `code : `) : `evaluer-m5` → « Le tri », `fusion` → « Le raccourci », `fusion-2` → « Le raccourci prudent ». La référence `aucune` est appelée « L'agent de base ». Toute politique absente de la table `NOMS_METHODES` fait échouer la construction du site (`throw new Error`).

• **Scroll par section :** chaque écran occupe la hauteur de la fenêtre et un geste de scroll mène à la section suivante (CSS `scroll-snap-type: y mandatory`, sans bibliothèque). Les écrans plus hauts que la fenêtre (5 et 6) utilisent `proximity` ou un défilement interne. Respect de `prefers-reduced-motion` et navigation clavier.

• **Mascotte animée :** sur un rail latéral, elle descend avec la progression du scroll et se déplace de gauche à droite. Pacman est abandonné. **Mascotte retenue par Mathis le 19/12 : un surligneur jaune** qui surligne les chunks utiles et barre les neutres (écho au surlignage et à l'idée « garder l'essentiel »).

• **Schémas animés par écran :** écran 2, nuage qualité/tokens en SVG ; écran 3, rangée de chunks colorés utile/neutre/gênant dont les neutres disparaissent ; écran 4, mini-schéma de l'agent (planifier, récupérer, évaluer, répondre) montrant ce que chaque politique coupe, et pour `fusion` l'arrêt trop précoce ; écran 5, grille 30 × 5 ; écran 6, maquettes simples du juge, du bruit et des limites.

• **Technique :** Astro statique, îlots JS minimaux, `results.json` lu à la construction, page légère, aucun appel API.

• **Nom du projet :** titre de recherche inchangé. Pour l'URL et le dépôt, nom retenu par Mathis le 19/12 : `ContextLab` (un seul mot).

### Ordre des étapes

**1.** Sonde en lecture seule de `summary.json` (LF1), puis ticket de la brique données `results.json`.

**2.** Ticket de maquette réelle : écran 1, scroll par section et mascotte, pour juger la D.A sur du concret.

**3.** Tickets des autres écrans, un par écran ou par paire.

## 4. Données du site (M6-D1)

**But :** produire `data/site/results.json` de façon déterministe, sans appel API ni réseau, en réutilisant `lab/langfuse_export.py` (`RUNS`, `preparer_tous_runs`), `summary.json` de LF1 (URL publiques des 150 traces) et `data/eval/m4-chunk-importance.json`. Aucune date ni horodatage dans la sortie (81 142 octets).

### Structure de `data/site/results.json`

• **`paires` :** 3 comparaisons appariées (`evaluer-m5` vs `48791250354`, `fusion` et `fusion-2` vs `49628970257`) avec `politique`, `run`, `reference`, `delta_tokens_pct`, `notes_identiques`, `note_moyenne`, `note_moyenne_reference`, `tokens_prompt`, `tokens_prompt_reference`.

• **`runs` :** 5 objets `{run, politique, tokens_prompt, tokens_sortie, appels, notes:{juste,partiel,faux}}` dans l'ordre de `RUNS`.

• **`questions` :** 30 objets `{qid, question, runs:{<run_id>:{note, tokens_prompt, n_appels, trace_id, trace_url}}}`.

• **`chunks` :** `{retraits:[{qid, chunk_id, statut, tokens}], resume:{utile,neutre,genant}, tokens:{utile,neutre,genant,total}}`, restreint aux questions `stable is True` (187 retraits).

• **`projet` (M6-D1b) :** `{corpus:{nom, demi_pages, chunks, variante}, agent:{modele, k, variante}, embeddings:{modele, dimension}, juge:{modele, accord, kappa, n_communes}, questions:{total, distracteurs, enchainees}}`, lu depuis `pages.jsonl`, `agent/config.py`, `rag/config.py`, `lab/ablation_judge.py` (par regex sans import réseau), `data/eval/accord-m2.json` et `data/questions-m3.json`.

### Fichiers et tests

• `lab/build_results.py` : `_resumer_run`, `_construire_paires`, `_construire_questions`, `_construire_chunks`, `_lire_modele_juge`, `_construire_projet`, `construire_results`, `main` (`--artefacts`, `--summary`, `--m4`, `--questions`, `--sortie`). Aucun import réseau (`langfuse`, `requests`, `httpx`).

• `data/site/results.json` : généré localement depuis les 5 artefacts M5 et `.agent-work/lf-export-50300681723/summary.json`.

• `tests/test_build_results.py` (12 tests dans `check.sh`) : `test_results_paires_chiffres_figes`, `test_results_150_urls_traces`, `test_results_notes_egales_data_eval`, `test_results_chunks_m4`, `test_results_tokens_par_run`, `test_build_results_deterministe_fixture`, `test_build_results_sans_reseau`, `test_build_results_refuse_url_manquante`, `test_results_poids_borne`, `test_build_results_projet`, `test_build_results_projet_fichier_a_jour`, `test_build_results_projet_cles_existantes`.

## 5. Maquette & squelette du site (M6-M1 à M6-S1)

**But :** valider la direction artistique néo-brutaliste minimaliste sur une page Astro statique réelle : 6 sections plein écran avec accroche au scroll, écran 1 (« Le projet » : texte technique / bouton `T` non-tech interpolé depuis `results.projet` + définitions + schéma animé en 4 pas), écran 2 (« Résultats » : 3 cartes politiques à gauche et graphique SVG à droite dans `.grille-resultats`, bouton « Voir la preuve ↓ » dans `.pied-resultats`), écran 3 (« Beaucoup de chunks ne changent rien ») en barre proportionnelle interactive, écran 4 (« Ce que chaque méthode fait perdre » : 3 fiches à mini-schémas et changements mesurés), mascotte surligneur jaune sur rail latéral, écrans 5 et 6 en cadres « À venir ».

### Arborescence `site/`

• `site/package.json` (`"type": "module"`, scripts `dev`, `build`, `preview`, dépendance unique `"astro": "7.5.2"` épinglée) et `site/package-lock.json` (`node_modules/` de 173 Mo, `site/dist/` et `site/.astro/` ignorés dans `.gitignore`).

• `site/astro.config.mjs` (`output: "static"`, `integrations: []`).

• `site/src/styles/global.css` : pile typographique système uniquement, `--rayon: 0` (zéro coin arrondi), famille `.carte` (contour 2 px, ombre dure) et famille `.cadre-coins` (`border: 1px solid`, `--coin: 18px`, `--coin-epais: 3px`, 8 `linear-gradient` en `background-image`, `background-repeat: no-repeat`, sans ombre), `scroll-snap-type: y mandatory` sur `html`, `min-height: 100svh` et `scroll-snap-align: start` sur `.ecran`, styles de l'écran 2 (`.sous-titre-ecran`, `.grille-resultats` en 2 colonnes dès `1100 px`, `.pied-resultats`, `.point-lien:focus-visible`, transition `600 ms` sur `.point-methode`), styles de l'écran 3 (`.zone-barre`, `.libelle-barre`, `.barre-chunks` de hauteur `--hauteur-barre: 72px`, `.reste-barre`, `.groupe-chunks` et `.bloc-chunk` en `flex-basis: 0` avec `transition: flex-grow 700ms ease`, neutre en gris plein `var(--chunk-neutre)` sans hachure, `.barre-chunks[data-barre="sans-neutres"][data-rempli="false"]` à `flex-grow: 0 !important`, `.btn-retirer:focus-visible`), styles de l'écran 4 (`.grille-fiches` 3 colonnes dès `1100 px` puis 1 colonne, `.fiche-methode`, `.mini-schema-agent` avec `.pastille-mini-filtre` et `.pastille-mini-fusion`, `.liste-changements` et `.pastille-sens`), `@media (prefers-reduced-motion: reduce)` (`scroll-behavior: auto`, animations désactivées, mascotte, points de l'écran 2 et `.bloc-chunk` / `.groupe-chunks` de l'écran 3 figés).

• `site/src/components/Mascotte.astro` : surligneur jaune en `<svg aria-hidden="true" role="presentation">` fixé à droite dans `#mascotte-rail`, déplacé en `requestAnimationFrame` sur `scroll` (position verticale proportionnelle à la progression, décalage horizontal `sin(progression × 6π) × 14 px`, immobile sans JS ou sous `prefers-reduced-motion`).

• `site/src/pages/index.astro` : importe `../../../data/site/results.json` à la construction, associe chaque `paires[].politique` via `NOMS_METHODES` (lève `Error` si absente) aux noms parlants (« Le tri », « Le raccourci », « Le raccourci prudent ») et à leur mécanisme (`.mecanisme`), formate `delta_tokens_pct` via `toLocaleString("fr-FR", {minimumFractionDigits: 1})` avec signe moins typographique `−` face à « l'agent de base », place le code technique en bas de carte (`.code-technique`), affiche en écran 1 `.texte-projet` (bouton `.btn-version` `T` caché sans JS + `.version-technique` et `.version-simple` interpolées depuis `results.projet`, script inline `<= 20` lignes), les 2 cartes « En clair » (« Agent RAG », « Token ») en `.cadre-coins` et `.schema-projet` en 4 pas, en écran 2 `.grille-resultats` (3 `.carte-politique` empilées + `.cadre-graphique`) et `.pied-resultats` (« Voir la preuve ↓ », `5` → `#ecran-5`), l'écran 3 complet, l'écran 4 (3 `article.carte.fiche-methode` sans script) et les sections `ecran-5` et `ecran-6` en `.cadre-coins.carte-a-venir`.

### Écran 2 — « Trois façons d'alléger l'agent, comparées » (M6-E2 / M6-S1)

• **Graphique SVG inline (`viewBox="0 0 640 400"`, `role="img"`, `aria-label`, dans `.cadre-coins`) :** aucun script pour le dessiner ; généré au build depuis `results.paires` (`tokens_prompt`, `tokens_prompt_reference`, `note_moyenne`, `note_moyenne_reference`, `notes_identiques`, `delta_tokens_pct`).

• **Échelles et choix de l'axe tronqué :** axe horizontal de `50` à `105` % (graduations tous les `10`, orienté de la droite `105` vers la gauche `50` afin qu'un gain de tokens se lise comme un déplacement vers la gauche). Axe vertical tronqué de `0,5` à `0,8` (graduations tous les `0,1`, mention visible « axe tronqué » dans le coin du cadre) avec lignes de grille horizontales tous les `1/30` pour rendre lisible l'écart minimal mesurable (1 question sur 30).

• **Points et étiquettes :** « L'agent de base » en gris à l'abscisse `100` (`0,700`) et 3 carrés de `14 px` (coins carrés) colorés par méthode (`evaluer-m5` `86,0 %` / `0,667`, `fusion` `56,3 %` / `0,667`, `fusion-2` `75,9 %` / `0,700`), chacun enveloppé dans `<a href="#ecran-4">` focalisable avec `<title>`. Décalages verticaux distincts des étiquettes (`-14 px` sauf `fusion-2` à `-30 px`) pour éviter tout recouvrement entre `evaluer-m5` et `fusion-2`.

• **Animation :** script inline de moins de 20 lignes (`IntersectionObserver`) qui fait glisser les 3 points depuis l'abscisse de la référence vers leur place en `600 ms` au premier affichage de `#ecran-2` ; sans JS ou sous `prefers-reduced-motion: reduce`, les points restent directement à leur place.

### Écran 3 — « Beaucoup de chunks ne changent rien » (M6-E3 / M6-E3c / M6-S1)

• **Deux barres proportionnelles à même échelle (`.cadre-coins.cadre-barre`) :**
  1) Barre du haut (`data-barre="complet"`, libellé « Tous les retraits testés ») : 3 groupes `.groupe-chunks` (`utile`, `neutre`, `genant`) contenant les 187 `<span class="bloc-chunk" data-statut="...">` lus dans `results.chunks.retraits`, avec `flex-grow` égal à `tokens` (`flex-basis: 0`), hauteur `--hauteur-barre` (`72 px`), séparation `1 px` de fond blanc et `title` « `<chunk_id>`, question `<qid>` : `<tokens>` tokens ». Elle reste intacte au clic.
  2) Barre du bas (`data-barre="sans-neutres"`, libellé « Sans les neutres », `hidden` et `data-rempli="false"` au départ, dans son propre `.cadre-coins.cadre-barre`) : les groupes `utile` puis `genant` avec leurs 43 blocs `.bloc-chunk` (38 + 5), suivis de `<span class="reste-barre" style="flex-grow: {tokensNeutres}">` (issu de `results.chunks.tokens.neutre`, jamais en dur) pour conserver la même échelle (`23,0 %` colorés).

• **Légende et honnêteté :** 3 entrées calculées depuis `results.chunks.resume` et `results.chunks.tokens` (`utiles`, `neutres`, `gênants` avec nombre de retraits, tokens formatés et part en % du total) ; avertissement visible « Mesuré un chunk à la fois : retirer plusieurs chunks neutres ensemble n'est pas garanti sans effet. C'est ce que testent les trois méthodes de l'écran 4. »

• **Interaction (script inline `<= 30` lignes, sans `fetch` ni URL) :** bouton `.btn-retirer` (`aria-pressed="false"`, caché sans JS via `hidden`) et touche `N` ouvrent la 2e barre (retrait de `hidden`, puis passage de `data-rempli` à `"true"` au frame suivant : remplissage de `0` vers `23,0 %` en `700 ms`, ou instantané sous `prefers-reduced-motion: reduce`), basculent le libellé vers « Remettre les neutres » et affichent « Sans les neutres, il reste X % des tokens testés. » sous la 2e barre. À la fermeture : `data-rempli="false"`, puis `hidden` après la transition. Sans JS, la 2e barre et le bouton restent cachés.

### Variables CSS et touches clavier

• Palette (`:root` dans `global.css`) : `--bg` (`#f5f5f0`), `--ink` (`#1d1d1b`), `--muted` (`#6b6b66`), `--highlight` (`#eef27c`), `--bon` (`#12a36b`), `--mauvais` (`#e5352b`), `--chunk-utile` (`var(--bon)`), `--chunk-neutre` (`#c4c4be`), `--chunk-genant` (`var(--mauvais)`), `--ref` (`#8a8a85`).

• Raccourcis clavier : touches `1` à `6` sautent à `#ecran-1`..`#ecran-6` ; touche `N` bascule les chunks neutres sur l'écran 3 ; `↑` / `↓` gardent le défilement natif.

### Écran 4 — « Ce que chaque méthode fait perdre » (M6-E4)

• **Données calculées au build (`changements`, `nbBaisses`, `nbHausses`) :** pour chaque paire de `results.paires`, filtre `results.questions` où la note diffère de `paire.reference` (ordre des questions conservé, notes exactes `faux < partiel < juste`, `appelsAvant`/`appelsApres` depuis `n_appels`, `traceUrl` depuis `trace_url`). Mesuré sur `results.json` : `evaluer-m5` 2 baisses / 0 hausse (`m13` `partiel → faux`, `m25` `partiel → faux`), `fusion` 4 baisses / 1 hausse (`m07` `faux → juste`, `m16`/`m19`/`m20` `juste → partiel`, `m25` `partiel → faux`), `fusion-2` 1 baisse / 1 hausse (`m07` `faux → partiel`, `m25` `partiel → faux`).

• **Structure, accessibilité et rendu :** 3 `article.carte.fiche-methode` dans `.grille-fiches` (3 colonnes dès `1100 px`, 1 colonne en dessous), zéro `<script>`, zéro `cadre-coins` (8 `.cadre-coins` et 2 `carte-a-venir` restantes sur le site), mini-schéma `role="img"` + `aria-label` via `SCHEMA_METHODES`, pastilles ▼/▲ (`aria-label="baisse"`/`"hausse"`), liens `trace` (`rel="noopener noreferrer"`, `aria-label="Trace Langfuse de la question {qid}"`). Hauteur mesurée à `1440 × 900` : section `900 px`, contenu `566,4 px`, cartes `436,1 px`, zéro débordement horizontal (`1440`, `1100`, `390 px`).

### Écran 5 — « Les preuves, question par question » (M6-E5)

• **Grille :** un `<table class="grille-preuves">` accessible (légende `sr-seulement`, en-têtes de colonnes `scope="col"` pour les 30 questions et de lignes `scope="row"` pour les 5 séries, dans l'ordre de `results.runs`) dans un `cadre-coins.cadre-preuves`, avec défilement horizontal sous `860 px`. Chaque case est un lien `a.case-preuve` (`target="_blank"`, `rel="noopener noreferrer"`) vers `trace_url`, colorée par `data-note` (juste vert, partiel jaune surligneur, faux rouge) ; 150 cases au build.

• **Cadre épais :** `data-differe="true"` quand la note diffère de celle de la référence de la paire (9 cases : 2 pour « Le tri », 5 pour « Le raccourci », 2 pour « Le raccourci prudent »). Les deux séries de l'agent de base sont étiquetées « référence de … » d'après `results.paires`.

• **Bruit de mesure affiché (`bruitBase`) :** les deux runs `aucune` donnent des notes différentes sur 9 questions sur 30, plus que les notes changées par chaque méthode (2, 5, 2). Le paragraphe `.alerte-bruit` le dit sans conclure sur la cause. Tests : `test_site_ecran5_donnees`, `test_site_ecran5_structure`. Limite : l'accès public aux traces Langfuse n'est pas vérifié (à vérifier par Mathis).

### Écran 6 — « Méthode et limites » (M6-E6)

• **Données :** `results.methode` (ajouté à `data/site/results.json` par `lab/build_results.py::_construire_methode`) : `calibration` (accord et kappa de M2 sur 39 réponses, de M3 sur 10 cas douteux) et `bruit_repetition` (même prompt rejoué deux fois : 3 questions sur 30 changent de note). Aucune valeur en dur dans `index.astro` ; tests `test_build_results_methode` et `test_build_results_methode_fichier_a_jour`.

• **Structure :** deux `article.cadre-coins.carte-methode` (« Comment on mesure » : juge calibré, comparaison appariée, un chunk à la fois, bruit mesuré ; « Ce qu'on ne peut pas conclure » : 30 questions, un corpus, un modèle ; bruit de l'agent de base supérieur aux écarts des méthodes ; neutre mesuré un par un ; un seul juge ; gains en tokens de prompt seulement), un lien vers le dépôt GitHub public. Tests : `test_site_ecran6_donnees`, `test_site_ecran6_structure`. Plus aucune `carte-a-venir` : `test_site_cadre_coins_usage` attend 9 `.cadre-coins`.

• **Écarté volontairement :** « coût Langfuse théorique contre coût réel nul » (aucune source chiffrée trouvée dans les fichiers du dépôt) ; liste détaillée des pistes abandonnées (renvoi vers `docs/PISTES_ABANDONNEES.md` par le dépôt).

### Bruit de mesure (décision du 19/12 soir)

• **Deux bruits distincts, deux mots :** une « exécution complète » est l'agent de base rejoué sur les 30 questions (deux existent : 9 questions sur 30 reçoivent une note différente, pour la même note moyenne `0,700`) ; un « rejeu » est le même prompt d'une étape rejoué deux fois (M4b : 3 questions sur 30). Aucune valeur en dur : `bruitBase`, `moyenneBaseFormatee`, `maxChangementsMethode` (5) et `methode.bruit_repetition` sont calculés au build depuis `results.json`.

• **Où :** encadré « Lire avec prudence » à l'écran 2 (colonne du graphique, sous la légende), phrase d'explication sous la grille de l'écran 5, deux lignes de l'écran 6. Formulation : « chaque méthode change au plus 5 notes », jamais « aucune méthode » (le mot « aucune » est réservé au contrôle `test_site_reference_renommee`). Test : `test_site_bruit_mesure`.

### Graphe complet de l'agent (écran 4, décision du 19/12 soir)

• **Composant :** `site/src/components/GrapheAgent.astro`, SVG statique placé en tête de l'écran 4 (avant les 3 fiches). Il reproduit `build_agent_graph` de `agent/graph.py` : nœuds `planifier`, `recuperer`, `evaluer`, `outil`, `repondre` ; arêtes `START→planifier→recuperer→evaluer`, `evaluer→repondre`, `evaluer→outil→recuperer` (boucle), et deux arêtes en pointillé propres aux méthodes d'allègement : `recuperer→repondre` (plafond de tours atteint) et `evaluer→END` (l'étape évaluer a déjà rédigé la réponse : les deux raccourcis). Les nœuds qui appellent le modèle (planifier, évaluer, répondre) portent l'étiquette LLM ; c'est ce que compte « appels » dans les fiches. Plafond de tours = `results.projet.agent.max_tours` (ajouté par `lab/build_results.py` depuis `MAX_TOURS`).

• **Preuve de fidélité :** `test_site_graphe_agent_fidele` compare nœuds, arêtes, arêtes pointillées et étiquettes LLM du dessin à `agent/graph.py` (testé par mutation : retirer une arête ou changer une étiquette fait échouer le test) ; `test_site_graphe_agent_structure` vérifie l'accessibilité, l'absence de « 2 tours » en dur et `max_tours`. Le texte `mecanisme` est retiré des fiches de l'écran 4 (redondant avec l'écran 2).

### Écran 1 : retours de Mathis du 19/12 (soir)

• **Texte :** `.texte-projet p` sur toute la largeur du conteneur (écran de 872 px de haut mesuré à 1440 x 900, limite 900). Bouton « Version non-tech » / « Version tech » (libellé de largeur stable, `min-width: 8.6em`). Trois définitions sans cadre ni pastille « En clair » (`<dl class="grille-definitions">`) : « Agent RAG ? », « Token ? », « Chunk ? » (chunk : de `tokensChunkMin` à `tokensChunkMax` tokens, calculés depuis `results.chunks.retraits`, soit 194 à 411).

• **Contenu :** les règles du football sont nommées (IFAB, en vigueur depuis `REGLES_EN_VIGUEUR_DEPUIS`, littéral contrôlé contre `data/corpus/SOURCE.md`) ; « questions multi-étapes » est défini par « au moins deux passages du règlement » (vrai pour les 30 questions de `data/questions-m3.json`, contrôlé par `test_site_ecran1_texte`).

• **Schéma :** les 4 pastilles de l'agent restent sur une ligne (`nowrap`, colonne du pas 2 plus large) ; légende du pas 3 sans identifiant de question (« N chunks reçus : U utiles (vert), M sans effet (gris) », valeurs calculées) ; la question d'exemple est hors du cadre, au-dessus, en noir (`.question-exemple`).

• **Noir :** les textes de lecture (`.intro-ecran`, `.definition`, `.legende-*`, `.mecanisme`, `.avertissement-chunks`, `.sous-titre-delta`, `.graphe-agent-legende`) utilisent `--ink` ; `--muted` reste pour le secondaire (codes, graduations, mentions). Test : `test_site_texte_noir`.

• **Retours suivants (même soirée) :** le titre « Le projet : un agent et son banc d'essai » n'est plus affiché (présent pour les lecteurs d'écran seulement) ; l'étiquette de la question devient « Exemple » ; les parenthèses longues (modèle de l'agent, corpus avec IFAB, date et embeddings, modèle du juge, définition du kappa) sont des bulles au survol et au focus clavier (`.bulle`, `tabindex="0"`, `role="tooltip"`, script d'ajustement pour rester dans la fenêtre) ; les 3 définitions retrouvent leur cadre (`.definition.cadre-coins`, 10 `.cadre-coins` au total). Hauteur de l'écran 1 : 812 px. Tests : `test_site_bulles_survol`, `test_site_cadre_coins_usage`.

• **GitHub :** logo cliquable (`IconeGithub.astro`, SVG en ligne) à côté de la marque, `rel="noopener noreferrer"`, zone de 30 px. Test : `test_site_lien_github`. Le lien en bas de l'écran 6 est conservé.

### Squelette et fil conducteur (décision du 19/12 nuit)

• **Ordre des 7 écrans** (un récit en questions) : **1** Le projet (+ résultat annoncé) → **2** Le constat (chunks, ancien écran 3) → **3** Trois façons d'alléger l'agent (nouveau : graphe complet + 3 méthodes expliquées + mini-schémas) → **4** Moins de tokens, quelle qualité ? (résultats, ancien écran 2) → **5** Ce que chaque méthode fait perdre (ancien écran 4, sans graphe ni mini-schémas) → **6** Les preuves (ancien écran 5) → **7** Méthode, limites et conclusion (ancien écran 6 + « En bref »). **Les sections de cette spec écrites avant cette date gardent l'ancienne numérotation** : correspondance ancien → nouveau : 1→1, 2→4, 3→2, 4→5, 5→6, 6→7.

• **Transitions :** chaque écran 1 à 6 se termine par un lien « Suite » portant la question qui relance (table `SUITES`) et la touche de l'écran suivant ; aucun texte ne cite un numéro d'écran (la numérotation peut changer). Le résultat est annoncé à l'écran 1 puis détaillé à l'écran 4 par la même phrase calculée (`gainMin`, `gainMax`, `maxChangementsMethode`, `bruitBase`) ; la conclusion « En bref » de l'écran 7 vient de `methodeSansPerte` (méthode dont la note moyenne ne baisse pas, avec le plus grand gain).

• **Navigation :** le rail de la mascotte porte 7 repères numérotés cliquables (`.rail-etapes`, nom accessible « Écran N : … », repère de l'écran courant par `aria-current`) ; l'ancienne ligne « Touches 1 à 6 » de l'écran 1 est supprimée ; les touches 1 à 7 sont gérées. Le bouton de version tech / non-tech est dans la barre du haut de l'écran 1.

• **Tout tient dans la fenêtre :** hauteur de contenu mesurée (Chrome headless, `.conteneur` + marges) pour une fenêtre utile de 780 px : 729, 490, 744, 765, 510, 716, 617 px (écrans 1 à 7) ; à 900 px : 729, 496, 751, 771, 510, 723, 623 ; à 720 px de large : mêmes ordres de grandeur. Sous 760 px de haut ou 900 px de large, l'aimantation du défilement devient `proximity` : rien n'est coupé. Cette mesure est manuelle (Chrome), pas un test automatique : à refaire après toute modification d'un écran. Marge d'erreur : la barre du navigateur retire 90 à 130 px de la fenêtre ; une fenêtre utile inférieure à 765 px fait déborder l'écran 4.

• **Tests :** `test_site_fil_conducteur`, `test_site_ecran3_methodes`, `test_site_sept_sections`, `test_site_mascotte` (rail), `test_site_squelette_titres` (7 titres).

### Retours des écrans 1 et 2 (19/12, nuit, suite du squelette)

• **Écran 1 :** le bloc « Résultat » est supprimé (le résultat reste annoncé à l'écran 4 et conclu à l'écran 7) ; les trois définitions deviennent une ligne « Trois mots à connaître » placée avant le texte d'explication : **Agent RAG**, **Token**, **Chunk**, chacun surligné (le terme, pas le texte), définition dans une bulle au survol, au focus clavier et au toucher (`.mots-cles`, `.bulle`) ; les grosses flèches entre les 4 pas du schéma sont supprimées (les petites flèches de la chaîne de l'agent restent). Hauteur mesurée (fenêtre utile de 780 px) : 600 px.

• **Écran 2 : récit de mesure en trois temps, sans bouton ni touche N** (`<ol class="recit-mesure">`) : **1** Mesurer sur une question (on pose une question, l'agent cherche des chunks, on en retire un, on rejoue, le juge note ; question d'exemple et barre de ses 10 chunks, légende utile / neutre / gênant) ; **2** Répéter sur toutes les questions (187 retraits, barre complète et légende des comptes) ; **3** Le gain idéal et son piège (barre « sans les neutres » animée à l'arrivée sur l'écran, 23,0 % des tokens testés suffiraient ; les neutres ne se connaissent qu'après les avoir tous testés un par un, et chaque mesure retire un seul chunk). Question « Suite » : « Comment alléger l'agent sans connaître les neutres à l'avance ? ». Tous les nombres viennent de `results.json`. Hauteur mesurée : 652 px.

• **Précision d'honnêteté :** le texte ne dit pas que les méthodes « devinent » les neutres : seul « Le tri » écarte des chunks, les deux raccourcis suppriment une étape de l'agent.

• **Tests :** `test_site_ecran2_recit` (nouveau), `test_site_ecran3_structure` (réécrit pour le récit ; noms hérités de l'ancienne numérotation), `test_site_ecran1_schema_structure` (plus de grosse flèche), `test_site_bulles_survol`, `test_site_fil_conducteur`, `test_site_cadre_coins_usage` (8 cadres). Contrôle par mutation : un bouton remis à l'écran 2, une grosse flèche remise, ou le bloc Résultat remis à l'écran 1 font échouer les tests.

### Retours des écrans 1, 2 et 3 (19/12, nuit, deuxième passe)

• **Écran 1 :** la mention est « (survole) » ; les définitions n'apparaissent qu'au survol (le focus clavier les affiche aussi, invisible dans le libellé) ; plus d'air (0,9 rem) entre le texte et la ligne « Exemple ».

• **Écran 2 :** espace de 1,5 rem entre les trois temps ; les légendes visibles sont supprimées : chaque chunk de la barre d'exemple et chaque groupe des deux autres barres porte une bulle au survol (`.bulle.zone-survol`, calque `.survol-groupes` aligné sur la barre car celle-ci coupe ce qui dépasse), avec une phrase « Survole … » sous chaque barre. Les définitions utile / neutre / gênant restent écrites une fois dans le temps 1.

• **Écran 3 :** les trois cartes et leurs mini-schémas sont supprimés. Quatre onglets (`role="tablist"`) : « L'agent de base » (sélectionné au départ), « Le tri », « Le raccourci », « Le raccourci prudent » ; un panneau par onglet avec un `GrapheAgent` (prop `methode`) et une phrase « Ce qui change ». Navigation aux flèches gauche et droite (les chiffres restent réservés à la navigation entre écrans). Ce que montre chaque graphe, d'après `agent/graph.py` : les trois méthodes partagent l'arête pointillée récupérer vers répondre au plafond de tours ; le tri filtre seulement ce que lit évaluer au 1er tour (répondre reçoit tous les chunks) ; le raccourci ajoute l'arête pointillée évaluer vers la fin ; le raccourci prudent la limite au 2e tour. Correction : l'ancien texte du tri attribuait à tort la limite de tours à cette seule méthode.

• **Preuves :** `test_site_graphe_agent_fidele` (arêtes dessinées = arêtes du code, gardes de politique lues dans le code, `"repondu": True` unique dans la branche fusionnée), `test_site_ecran3_methodes`, `test_site_graphe_agent_structure`, `test_site_ecran3_structure` (légendes remplacées par bulles), tous dans `check.sh` ; mutations vérifiées (arête retirée, `role="tab"` cassé, légende remise : chacune fait échouer un test).

• **Hauteurs mesurées** (fenêtre utile 780 px, Chrome headless, mesure manuelle) : écrans 1 à 7 = 608, 718, 598, 765, 510, 716, 617 px.

### Retours du 19/12 (soir) : libellés qN, liste des questions, écran 4 en tableau, écran 3 expliqué

• **Libellés :** `libelleQuestion(qid)` donne `q7` pour `m07` (grille des preuves, fiches de pertes, panneau). Test : `test_site_questions_libelles`.

• **Grille des preuves (écran 6) :** colonne de série en nom court (« Base 1 », « Le tri »…), le détail (référence, nombre de justes/partielles/fausses) en `title` au survol ; cases sans coche ni croix : couleur pleine (juste, faux) et trame rayée (partiel), cadre épais pour une note différente. Limite assumée : sans glyphe, juste et faux ne se distinguent que par la couleur (vert / rouge) ; le survol et le nom accessible de la case donnent la note.

• **Bouton « Liste des questions » (toutes pages, haut à droite)** : `<dialog>` ouvert par `showModal()` (panneau latéral, Échap natif, clic sur le fond, bouton Fermer), 30 lignes `qN` + énoncé + lien « trace » Langfuse de la première exécution de l'agent de base ; en tête, 2 phrases expliquant Langfuse ; une ligne reprise à l'écran 7. Aucune donnée ni appel ajouté. Test : `test_site_liste_questions`.

• **Écran 4, tableau à barres** (remplace les 3 cartes et le nuage) : 4 lignes (agent de base à 100 %, puis les 3 méthodes), barre de tokens de prompt (% de la propre référence de la paire), barre de note moyenne sur l'échelle complète 0 à 1 (axe non tronqué), notes identiques ; le détail de la méthode (mécanisme, baisses/hausses, code) au survol du nom ; « ? Lire avec prudence » en bulle. Tests : `test_site_ecran2_structure` (tableau), `test_site_ecran2_mouvement` (accessibilité du survol), `test_site_bruit_mesure`.

• **Écran 3 :** une phrase d'explication (`EXPLICATIONS_METHODES`) au-dessus de chaque graphe ; graphes allégés (plus de sous-texte dans les nœuds, plus de note interne, étiquettes raccourcies). Fidélité au code inchangée (`test_site_graphe_agent_fidele`).

• **Écran 1 :** barre de l'étape 4 alignée sur celle de l'étape 3 (note du juge en absolu sous la barre, `.visuel-pas` à 62 px). Test : `test_site_ecran1_schema_alignement`.

• **Hauteurs mesurées** (fenêtre utile 780 px, mesure manuelle) : écrans 1 à 7 = 626, 718, 631, 629, 510, 569, 639 px.

### Retours d'audit pré-production (M6-F, hors Vercel)

• **Métadonnées & favicon :** `<meta name="description">` (153 caractères, sans chiffre), `og:title`, `og:description`, `og:type="website"`, `og:locale="fr_FR"`, `twitter:card="summary"`, favicon SVG en ligne carré (`#eef27c` / `#1d1d1b` encodés en `%23`, sans `rx`), sans `og:url` ni `og:image` (réservés à Vercel). Test : `test_site_meta_partage`.

• **Débordement horizontal & mobile :** `html, body { overflow-x: clip; }` (vérifié sans casser `scroll-snap-type: y mandatory` sur `#ecran-3` : `scrollY == offsetTop == 1560` à 1440×867). Sous `760 px` : `padding-top: 2.75rem` sur `.ecran` et `#ecran-1` (dégage le bouton « Liste des questions »), `.surligne` et `.pastille-agent` autorisent les retours à la ligne, `.visuel-agent` passe en `flex-wrap: wrap`. Sous `600 px` : `.tableau-resultats` passe en cartes empilées (`thead` masqué visuellement, `tr`/`td` en `display: block`, `td::before { content: attr(data-label) }`). Sous `520 px` : `.pas-schema` en 1 colonne. Mesures manuelles Chrome headless : `SW=1366` à 1366 px (avant 1552), `SW=500` à 500 px (avant 805 ; substitut de 390 px non mesurable en headless), hauteurs inchangées à 1440×867 (`626/718/631/629/510/569/639` ≤ 780 px). Tests : `test_site_debordement_horizontal`, `test_site_mobile_tableau_resultats`.

• **Clavier, dialogue, mascotte, libellés et tactile :** les deux gestionnaires globaux `keydown` (touche `T` et touches `1`–`7`) ignorent les frappes quand `dialog[open]` est ouvert ; le clic extérieur sur `#panneau-questions` teste `getBoundingClientRect()`. `Mascotte.astro` n'a plus d'attribut `rx=`. Les séries de base s'appellent « Base 1 » / « Base 2 » partout (`nomMethode` et texte de `#ecran-6`). Les 6 indications « Survole » / « survole » basculent vers « Touche » / « touche » sous `@media (hover: none)`. Tests : `test_site_clavier_dialog`, `test_site_mascotte_coins_carres`, `test_site_libelles_series`, `test_site_geste_tactile`.

### Tests et limites assumées

• **Écran 1, Le projet (« Le projet : un agent et son banc d'essai ») :** `site/src/pages/index.astro` choisit au build `qidDemo` (max de retraits dans `results.chunks.retraits`, première en cas d'égalité), `blocsDemo`, `questionDemo` et `noteRef` (run `politique === "aucune"`). Le cadre `article.cadre-coins.schema-projet` (`h3.sr-seulement`, `ol.pas-schema` 4 colonnes / 2×2 sous `800 px`, flèches `→` en CSS) affiche : 1) « Le règlement » (pile de feuilles → 12 barres représentatives), 2) « L'agent » (4 pastilles `planifier → récupérer (k chunks) → évaluer → répondre`), 3) « Le contexte reçu » (`blocsDemo` en `.bloc-schema`), 4) « Le banc d'essai » (retrait des `neutre` en `flex-grow` + `note du juge : {noteRef}`), puis `questionDemo` tronquée à 2 lignes (`title` complet). Script inline `<= 15` lignes (`IntersectionObserver`, seuil `0,5`, une fois) posant `data-lecture="true"` ; état final visible sans JS ou sous `prefers-reduced-motion: reduce`. Hauteur mesurée à `1440 x 900` : section `900 px`, schéma `140,8 px`.

• `tests/test_site.py` (37 tests dans `check.sh`) : `test_site_ecran5_donnees` et `test_site_ecran5_structure` (M6-E5), inclut `test_site_ecran1_schema_*` (M6-E1c), `test_site_ecran4_donnees`, `test_site_ecran4_structure` (M6-E4) et `test_site_cadre_coins_usage` (8 `.cadre-coins`, 2 `carte-a-venir`).

• **Limite H8 (build) :** non exécuté dans `check.sh` (`node_modules` de 173 Mo absent de l'environnement Python) ; vérifié localement par `cd site && npm run build` (1 page construite, `dist/index.html`, `230` `.bloc-chunk` = `187 + 43`). L'ajout du build dans Actions reste à décider dans un ticket dédié.

• **Limite H9 (rendu visuel) :** non testable automatiquement ; validé visuellement par Mathis via `npm run dev`.

> **Cadres validés par Mathis le 19/12 :** cadre fin à équerres épaisses (`cadre-coins`) et contour épais avec ombre dure coexistent ; coins carrés partout.

• **Partie Vercel (architecte, 19/12) :** projet `contextlab` déjà réglé (Root Directory `site`, preset Astro, `npm ci` / `npm run build`, sortie `dist`) et non relié à Git : les déploiements partent de la CLI, depuis la racine du dépôt, donc ni `vercel.json` ni option « fichiers hors racine » ne sont nécessaires tant que Git n'est pas branché (s'il l'est un jour, activer « Include source files outside of the Root Directory » pour que `data/site/results.json` reste lu). `og:url` et `og:image` pointent vers `https://contextlab-sooty.vercel.app/` (image `site/public/og.png`, 1200x630, carte sans chiffre) ; `twitter:card` = `summary_large_image`. Test : `test_site_meta_partage`.
