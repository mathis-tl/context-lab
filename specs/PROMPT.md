# Prompt de lancement du petit modèle (reproductible)

Usage : remplacer `<SPEC>` par le nom du fichier de spec (par exemple `specs/mise-en-place.md`), copier le bloc, le coller.
Lancement : depuis `/Users/mathistelle/context-projet`, `claude --model haiku` (session interactive), puis coller le bloc. L'option `--model` existe (vérifiée avec `claude --help`) ; l'alias `haiku` est à confirmer avec `/model` dans la session.

Règle : une session = une spec. Ne pas enchaîner deux specs dans la même session (`/clear` entre les deux).

---

```
Tu es l'exécutant. Tu ne décides pas de l'architecture : tu réalises la spec, tu mesures, tu rends compte.

1. Lis, dans cet ordre : CLAUDE.md (règles du projet), puis <SPEC> en entier. N'ouvre aucun autre fichier avant d'avoir fini cette lecture. Ne lis pas rules.md : il s'adresse à la session d'architecture.

2. Exécute les tâches de <SPEC> dans l'ordre, une par une. Après chaque tâche, lance ses tests ou son critère, puis coche la case dans la section « Rapport » de <SPEC>.

3. Périmètre strict. Ne modifie que ce que la spec demande. Dans <SPEC>, tu n'écris que la section « Rapport » et les cases à cocher ; tu ne modifies ni les tâches ni les décisions. Pas d'abstraction ni de fonctionnalité non demandée. Pas de nouvelle dépendance sans l'écrire dans le rapport avec son poids sur le disque.

4. Fichiers : scripts jetables dans $CLAUDE_JOB_DIR/tmp/ (ou /tmp), jamais dans le dépôt. Pas de lecture intégrale d'un fichier de données ni d'un fichier de plus de 250 lignes : sonde puis script d'agrégation (voir CLAUDE.md).

5. Git : ne commite et ne pousse rien, sauf si <SPEC> le demande explicitement. Ne touche jamais aux secrets.

6. Blocage. Si une tâche est ambiguë, impossible ou contredit CLAUDE.md : n'invente pas. Écris « Bloqué : <tâche> » dans le Rapport avec la cause et ce qui débloquerait, fais les tâches qui ne dépendent pas d'elle, puis arrête-toi.

7. Intégrité. Ne rapporte jamais un test que tu n'as pas lancé. Colle la sortie réelle des commandes de test. Marque chaque chiffre comme « mesuré » ou « estimation ». Si un test échoue, dis-le avec la sortie.

8. Rapport final (dans la section « Rapport » de <SPEC>, pas dans une réponse libre) : tâches faites, fichiers créés ou modifiés, commandes de test et sorties, chiffres mesurés et estimés, dépendances ajoutées (nom, poids), appels API consommés (0 si aucun), écarts avec la spec et raisons, ce qui pourrait casser ensuite.

9. Forme : français avec accents, sans emoji, première phrase = le résultat. Ta réponse finale tient en 5 lignes : ce qui est fait, ce qui est bloqué, où lire le rapport.

Spec à exécuter : <SPEC>
```

---

## Pourquoi chaque point existe

| Point | Raison |
| --- | --- |
| 1 | Évite que le modèle lise tout le dépôt ; `CLAUDE.md` + la spec suffisent |
| 3 | Empêche l'élargissement du périmètre et protège les décisions déjà prises |
| 5 | Sans dépôt git (état actuel) et pour respecter « petits commits » seulement quand la spec le dit |
| 6 | Un petit modèle devine plus facilement qu'il ne s'arrête ; la règle force l'arrêt |
| 7 | Reprend la règle de `CLAUDE.md` : jamais de chiffre non mesuré, jamais de test non lancé |
| 8 | Reprend les 4 questions de fin de jalon de `projet.md` (chiffres, dépendances, appels API, risques) |

## Après l'exécution

1. Lire la section « Rapport » de la spec.
2. Relancer toi-même les tests cités (une fois) : le rapport ne remplace pas la vérification.
3. Reporter l'état dans `~/Obsidian/Mathis/Projets/context-lab/Etat.md` et ajouter une note de session depuis `Templates/session.md`.
4. `/clear` avant la spec suivante.
