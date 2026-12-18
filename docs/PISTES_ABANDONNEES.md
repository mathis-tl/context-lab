# PISTES ABANDONNÉES (Pare-feu anti-boucle)

Ce fichier liste en **1 ligne factuelle par piste** les choix testés puis écartés. L'IA doit le consulter avant toute proposition pour ne jamais boucler dessus.

• **◾️ Groq comme fournisseur LLM gratuit :** écarté le 27/11 (API inaccessible lors des tests ; remplacé par Gemini 3.1 Flash Lite + Gemma 4 31B avec réserve xAI 5 $).

• **◾️ PyTorch et modèles d'embeddings lourds en local sur Mac M2 :** écarté (contrainte disque/RAM ; `fastembed` tourne uniquement dans le groupe `embed` sur GitHub Actions, avec un `FakeEmbedder` déterministe en local).

• **◾️ Utiliser la coordonnée `top` de `pdfplumber` pour détecter les barrés ou le bas de page :** écarté le 29/11 (l'écart entre `top` et la ligne d'écriture varie de `19,5 pt` entre Cambria et Cambria-Bold).

• **◾️ Confier du code algorithmique/géométrique complexe à `Haiku` :** écarté le 30/11 (provoque des boucles de rattrapage `M1a` → `M1a4` ; utiliser `Sonnet` pour l'exécution).

• **◾️ Coller les sorties complètes de tests et sondes dans les fichiers de spec :** écarté le 30/11 (faisait gonfler les `.md` jusqu'à 62 Ko et noyait l'Architecte ; remplacé par `.claude/check.sh` + `git diff` + retour de 15 lignes max dans `.agent-work/TICKET.md`).

• **◾️ Maintenir un second `Etat.md` à la main dans Obsidian comme source d'entrée pour l'IA :** écarté le 30/11 (provoquait une dérive entre le dépôt et Obsidian ; le dépôt est l'unique source de vérité et `scripts/sync_obsidian.py` met à jour Obsidian automatiquement en sortie).

• **◾️ Retirer seulement les `~~` du texte vectorisé :** écarté le 30/11 (fusionne ancienne et nouvelle règle, ex. p. 182 « six huit » ; remplacé par la décision D : `text` garde `~~…~~` pour l'agent, `embed_text` supprime les passages barrés).

• **◾️ Comparer les tailles de chunks avec un modèle d'embeddings qui tronque à 128 tokens, sans fenêtres (option A) :** écarté le 02/12 (`fixed-1600` : 44 ancres sur 55 invisibles pour la recherche, `fixed-800` : 14 sur 55 ; remplacé par la décision B : fenêtres de 128 tokens, score = meilleure fenêtre).

• **◾️ Fenêtres de 128 tokens sans chevauchement :** écarté le 02/12 (seule une phrase d'1 token est garantie entière dans une fenêtre ; avec 32 tokens de chevauchement, toute ancre de 33 tokens ou moins l'est ; coût estimé : environ 1 fenêtre de plus par chunk de 1 600 caractères).

• **◾️ Run Actions `46906834899` (`embed-eval.yml`, 02/12) :** mesure invalidée (fenêtres découpées par mots via `s.split()` au lieu des tokens du modèle : 903 fenêtres au lieu de ~1 108, troncature silencieuse au-delà de 128 tokens ; corrigé par `M1b2-fix` avec `ModelTokenizer`, fenêtre utile 126 / pas 94 et garde-fou `ValueError` > 128).

• **◾️ MiniLM avec fenêtres de 128 tokens comme modèle de recherche :** écarté le 02/12 (run `46926657076`, `recall@5` sur 40 questions : 0,375 à 0,525 selon la variante, contre 0,650 à 0,875 pour `gemma` sans fenêtres, run `46934188979`) ; remplacé par `google/embeddinggemma-300m` (M1b4, chunk entier, 768 dim).

• **◾️ Mélange modèle + recherche par mots (TF-IDF, poids 0,5) avec `gemma` :** écarté le 02/12 (questions réussies sur 40 : 25, 26, 32, 26 contre 26, 27, 35, 29 pour `gemma` seul, run `46934188979`).

• **◾️ `multilingual-e5-large` (option C, `e5`) :** non mesuré, abandonné pour l'instant le 02/12 (run `46934421970` annulé à 15 minutes : tests réels 7 min 39 s puis évaluation coupée après 7 min 26 s ; à reprendre seulement après correction de la sauvegarde des vecteurs du workflow).

• **◾️ Fenêtre de 126 tokens fixe sans recomptage après découpe :** écartée le 02/12 (retokeniser une fenêtre isolée peut ajouter 1 token : 23 fenêtres sur 263 à 129 tokens pour `fixed-1600`, 13/268 pour `structure`, 2/263 pour `fixed-800` ; corrigé par `M1b2-fix2` via paramètre `count` dans `make_windows`).

• **◾️ Client LLM qui ne réessaie que sur HTTP 429 (M2) :** écarté le 03/12 (run Actions `47145869826` : le premier appel à `gemini-3.1-flash-lite` reçoit un 503, aucun réessai, run interrompu ; remplacé par un client qui classe tous les codes d'erreur, voir `docs/stack.md` §9).

• **◾️ GitHub Models comme juge de repli :** écarté le 04/12 (service retiré le 30/07/2026 selon la doc GitHub : API et catalogue indisponibles pour tous).

• **◾️ Mistral (mode gratuit) comme juge :** écarté le 04/12 (le mode gratuit n'inclut aucun usage API : HTTP 402 tant qu'on n'achète pas de crédits).

• **◾️ OpenRouter (modèles `:free`) comme juge :** écarté le 04/12 (50 requêtes/jour sans achat ; 1 000/jour exige 10 crédits achetés, hors coût zéro ; calibration seule ≈ 50 notes).

• **◾️ Identifiant `gemma-4-26b-it` :** faux (404 `NOT_FOUND`, run `47394168571`) ; l'identifiant officiel est `gemma-4-26b-a4b-it`.

• **◾️ Gemma 4 31B (`gemma-4-31b-it`) comme juge :** écarté le 05/12 (12 questions notées sur 40 en 2 lancements, runs `47394168571` et `47399745046` ; 86 % de tentatives en 503 au 2e ; q04 épuise 1 024 tokens de sortie en raisonnement sans JSON) ; remplacé par `gemma-4-26b-a4b-it` avec raisonnement `minimal` (39 sur 40, run `47538475116`).

• **◾️ Seuil de 15 questions enchaînées (M3d1a) :** abandonné le 05/12 (11 réellement enchaînées après relecture, 6 fausses étiquettes sur 17 ; décision Mathis 05/12, seuil abaissé à 11).

• **◾️ Barème explicite `v1` du juge (M3) :** écarté le 05/12 (gain possible 3 désaccords sur 49 notes communes M2 + M3, tous « juge plus sévère » ; exigerait un nouveau run Actions et de nouvelles notes humaines ; une sévérité constante ne biaise pas les comparaisons M4/M5 ; décision Mathis).

• **◾️ Changer la taille de chunk pour réduire le contexte :** écarté le 08/12 (run `46985891650`, 40 questions : `fixed-800` à 10 chunks = 2 110 tokens et recall@5 0,875, identique à `fixed-1600` à 5 chunks = 2 105 tokens ; `structure` à 10 chunks −21 % de tokens mais 0,73 contre 0,80 sur 15 questions multi-étapes ; distracteurs plantés incompatibles hors `fixed-1600`).

• **◾️ Fusion dès le 1er `evaluer` comme réglage sans perte :** écarté le 16/12 (runs `49625494974` / `49628970257` : 3 questions sur 30 passent de `chercher` à `assez` au 1er `evaluer` (`m16`, `m19`, `m20`, toutes `juste` → `partiel`) ; conservé comme point extrême de la courbe ; remplacé par `fusion-2`, 28/30 notes identiques).
