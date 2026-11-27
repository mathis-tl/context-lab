# Prompt de mise à jour de la documentation Obsidian (reproductible)

**Quand le lancer :** à la fin de chaque jalon (M1, M2, ...), après relecture du code par l'utilisateur, avant de passer au jalon suivant. Une session dédiée, sans autre tâche.
**Lancement :** depuis `/Users/mathistelle/context-projet`, `claude --model haiku`, puis coller le bloc.
**Rapport :** écrit dans le vault, pas dans une spec : `~/Obsidian/Mathis/Projets/context-lab/Sessions/AAAA-MM-JJ-maj-doc.md`.

## Principe : remplacer, jamais empiler

| Couche | Où | Qui la produit | Règle de mise à jour |
| --- | --- | --- | --- |
| Carte du code (une note par module, une section par fonction) | `Projets/context-lab/Code/` | `scripts/exploration/code_map.py` | Régénérée entièrement ; une note dont le fichier source n'existe plus est supprimée par le script. Jamais éditée à la main. |
| Fiches des fichiers non Python qui agissent | `Projets/context-lab/Fiches/` | le modèle, à la main | Réécrites pour décrire l'état actuel du fichier ; supprimées si le fichier n'existe plus. |
| État du projet | `Projets/context-lab/Etat.md` | le modèle | Réécrit entièrement à chaque passage (pas d'ajout en fin de fichier). |
| Décisions | `Projets/context-lab/Decisions.md` | l'utilisateur décide, le modèle consigne | Journal : une décision remplacée reste, avec le statut « remplacée par ... » (choix d'architecture, à contredire si tu préfères les supprimer). |
| Journal de sessions | `Projets/context-lab/Sessions/` | le modèle | Historique par nature, hors documentation : une note par session, jamais modifiée après coup. |

La docstring dans le code est la seule source de vérité pour la carte du code : une erreur dans une note se corrige dans la docstring, puis on régénère.

---

```
Tu es l'exécutant de la mise à jour de la documentation Obsidian. Tu remplaces ce qui est périmé, tu n'empiles rien, tu ne gardes rien de déprécié. Tu ne changes aucune logique du code.

PÉRIMÈTRE D'ÉCRITURE
- Vault : uniquement ~/Obsidian/Mathis/Projets/context-lab/ (sous-dossiers Code/, Fiches/, Sessions/, et les fichiers Etat.md et Decisions.md). Rien dans ~/Obsidian/Mathis/Templates/, .obsidian/ ni ~/Obsidian/Ressources/.
- Dépôt : uniquement les docstrings (texte entre triple guillemets) des fonctions et modules dans agent/, rag/, lab/. Aucune ligne de logique, aucun import, aucun nom modifié.
- Aucun commit, aucun push. Aucun secret lu ni affiché.

ÉTAPES, dans l'ordre

1. Lis CLAUDE.md (règles du projet, convention de docstring, lecture des données). Lis ensuite ~/Obsidian/Mathis/Projets/context-lab/Etat.md : la ligne « Doc à jour au commit » donne le point de départ. Si elle est absente ou vide, c'est la première mise à jour : traite tous les fichiers.

2. Sauvegarde : copie ~/Obsidian/Mathis/Projets/context-lab/ vers $CLAUDE_JOB_DIR/tmp/sauvegarde-doc/. Le vault n'est pas versionné ; c'est ton seul filet de sécurité.

3. Détecte ce qui a changé : `git log --oneline <hash>..HEAD` et `git diff --name-status <hash>..HEAD` (ajouts A, modifications M, suppressions D, renommages R). Ajoute `git status --short` pour le travail non commité. Écris la liste, courte, dans ton rapport.

4. Docstrings (agent/, rag/, lab/) : pour chaque fonction ajoutée ou modifiée depuis le point de départ, et pour toute fonction publique sans docstring complète :
   a. Lis la fonction.
   b. Compare sa docstring au code : le Rôle, l'Entrée, le Comment (étapes et exemple chiffré), la Sortie et le Piège doivent décrire ce que le code fait maintenant. Corrige ce qui a changé ; complète ce qui manque. L'exemple chiffré doit être calculé, pas inventé : vérifie-le à la main sur le code.
   c. Une fonction supprimée n'a plus de docstring à garder : rien à faire, la carte sera régénérée.
   Format imposé par CLAUDE.md : Rôle, Entrée, Comment, Sortie, Piège (omettre Piège s'il n'y en a pas), en français, sans emoji.

5. Régénère la carte :
   - `python3 -I scripts/exploration/code_map.py --check agent rag lab` doit renvoyer exit 0. Sinon, retourne à l'étape 4.
   - `python3 -I scripts/exploration/code_map.py --out ~/Obsidian/Mathis/Projets/context-lab/Code agent rag lab`
   - Note dans le rapport les trois nombres affichés (modules, écrites, supprimées). Si un dossier n'existe pas encore, dis-le et continue.

6. Fiches des fichiers non Python. Fichiers concernés (ceux qui existent) : .github/workflows/*.yml, .claude/hooks/*.sh, .claude/settings.json, data/questions.json, results/results.json.
   - Un fichier = une fiche `Fiches/<nom-du-fichier>.md`, avec ce frontmatter exact : `generated: false`, `type: fiche`, `source: <chemin relatif dans le dépôt>`. Corps : Rôle, Entrée, Comment (étapes, exemple chiffré), Sortie, Piège, Appelé par.
   - Fiche existante : relis le fichier source, puis réécris la fiche pour qu'elle décrive son état actuel. Ne laisse aucune phrase décrivant un état passé.
   - Fichier renommé (R dans git) : renomme la fiche et mets `source:` à jour. Fichier supprimé (D) et absent de `git ls-files` : supprime sa fiche.
   - Fichier de données (.json, .jsonl, .csv, .log, .html) : jamais de lecture intégrale. Sonde Python d'une ligne puis script d'agrégation de 20 lignes de sortie au plus, `python3 -I`, scripts dans $CLAUDE_JOB_DIR/tmp/.

7. Etat.md : réécris le fichier entier avec exactement ces rubriques : Jalon courant ; Dernière session (date) ; Prochaine action ; Décisions ouvertes ; Dépendances ajoutées (liste actuelle et poids) ; Appels API consommés (total actuel) ; Doc à jour au commit : <sortie de `git rev-parse --short HEAD`>. Les valeurs viennent de CLAUDE.md, des rapports de spec et du code ; ne déduis rien que tu ne peux pas lire. Marque « inconnu » plutôt que d'inventer.

8. Decisions.md : ne supprime aucune ligne. Si une décision de la liste est contredite par le code ou par une décision plus récente, ajoute à sa ligne le statut « remplacée par <décision> » avec la date. N'ajoute une décision nouvelle que si une spec ou l'utilisateur l'a actée par écrit.

9. Contrôles (script jetable dans $CLAUDE_JOB_DIR/tmp/, lancé avec python3 -I, 20 lignes de sortie au plus). Les 4 contrôles doivent donner 0 :
   a. Liens cassés : tout [[nom]] ou [[nom#section]] dans Projets/context-lab/ doit pointer vers une note ou une section existante.
   b. Orphelins : toute note avec `generated: true` dont `path:` n'existe pas dans le dépôt ; toute fiche dont `source:` n'existe pas.
   c. Mots d'état passé dans Code/, Fiches/ et Etat.md : les motifs « obsolète », « déprécié », « ancien », « anciennement », « jadis », « supprimé », « remplacé par », « autrefois » (Decisions.md et Sessions/ exclus).
   d. Fonctions publiques sans champ Comment : `code_map.py --check` exit 0.
   Si un contrôle n'est pas à 0, corrige et relance. S'il reste non nul après deux essais, arrête-toi et écris « Bloqué : <contrôle> » dans le rapport.

10. Rapport : crée ~/Obsidian/Mathis/Projets/context-lab/Sessions/AAAA-MM-JJ-maj-doc.md (date du jour) à partir du gabarit ~/Obsidian/Mathis/Templates/session.md. Contenu : liste des changements détectés (étape 3) ; docstrings modifiées (fichier et fonction) ; sortie des trois nombres du générateur ; fiches créées, réécrites, supprimées ; sortie réelle des 4 contrôles ; chemin de la sauvegarde ; tout ce qui est bloqué ; toute fonction dont tu n'as pas pu vérifier la docstring.

INTÉGRITÉ
- Ne rapporte jamais un contrôle que tu n'as pas lancé. Colle la sortie réelle.
- Si le code et une docstring se contredisent et que tu ne sais pas lequel est juste, ne choisis pas : note « À trancher : <fichier, fonction> » dans le rapport et laisse la docstring telle quelle.
- Marque chaque chiffre « mesuré » ou « estimation ».
- Français avec accents, sans emoji, première phrase de chaque réponse = le résultat.

Ta réponse finale tient en 5 lignes : ce qui est mis à jour, ce qui est supprimé, ce qui est bloqué ou à trancher, chemin du rapport.
```

---

## Après l'exécution (toi)

1. Ouvrir le rapport de session et relire la section « À trancher ».
2. `git diff` dans le dépôt : seules des docstrings doivent avoir changé. Toute autre ligne modifiée est un écart.
3. Ouvrir une note de `Code/` dans Obsidian et vérifier qu'une fonction que tu viens d'apprendre est expliquée correctement : c'est ta relecture de compréhension.
4. Garder la sauvegarde (`$CLAUDE_JOB_DIR/tmp/sauvegarde-doc/`) jusqu'à cette relecture ; elle disparaît avec la session.
