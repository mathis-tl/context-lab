# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-03 (fin de session Architecture M2).



## 1. Ce qui s'est passé

• **Ticket M2 écrit, exécuté par Sonnet, puis ticket M2-fix** (test de l'invariant `concat(segments) == prompt` sur les 40 questions et 4 chemins, case `real_tests` du workflow, `.venv` remesuré). Relu par Opus : `check.sh` vert, un compte-rendu initial inexact (H7 couvert sur 3 questions seulement ; `.venv` annoncé 62 Mo contre 73 mesurés). Tickets archivés dans `.agent-work/TICKET-M1b5-clos.md` et `.agent-work/TICKET-M2.md` (non versionnés) ; `.agent-work/TICKET.md` contient le compte-rendu de M2-fix.

• **Run A raté deux fois** (run `47145869826`, tentatives 1 et 2) : HTTP 503 au premier appel Gemini, pas de réessai, run interrompu. **Sonde `quota-probe` relancée** (run `47151569616`) : `gemini-3.1-flash-lite` 20 appels sur 20 en 503 (le 28/11 : 20 sur 20 en 200), Gemma 14 sur 20 en 503. **Sonde courte** (run `47154778383`, branche `probe-35`) : 503 « high demand » sur 3.1, 200 sur `gemini-3.5-flash-lite`.

• **Erreur de méthode reconnue :** le ticket M2 ne traitait que le 429 alors que `docs/stack.md` §8 montrait déjà des 503 sur Gemma. Leçon écrite dans `docs/stack.md` §9 et `docs/PISTES_ABANDONNEES.md`, mémoire Claude `feedback-codes-erreur-api`.

• **Fait technique :** `gh workflow run` renvoie 404 pour un workflow absent de `main`. Contournement utilisé : déclencheur `push` temporaire sur branche jetable.



## 2. Points en suspens

• **Branches locales et distantes :** `m2-run-a` (M2 + déclencheur temporaire), `probe-35` (workflow de sonde jetable). Ne rien y pousser (chaque push relance des appels), ne jamais fusionner. Pour reprendre M2 proprement, partir du commit `f92094b` (sans le déclencheur) : `git switch -c m2-agent f92094b`.

• **Modifications non commitées dans `main` :** `CLAUDE.md` (à Mathis), `docs/stack.md`, `docs/PISTES_ABANDONNEES.md`, `docs/STATE.md`, `docs/HANDOFF_TRANSITION.md`. Les deux derniers existent aussi, en version M2 de Sonnet, sur `m2-run-a` : conflit prévisible à la fusion, à résoudre en gardant ces versions-ci.

• **Décision à confirmer par Mathis en début de session :** passage de l'agent à `gemini-3.5-flash-lite` (impacte `CLAUDE.md` et `docs/stack.md`). Il a répondu « ok on fait ça dans une autre session » : à reposer en une phrase avant d'écrire M2-fix2.

• **Non vérifié :** taux de JSON lisible et compteurs de tokens sur vrais prompts, comportement de `gemini-3.5-flash-lite` sur prompts longs, durée de la saturation de 3.1, avertissements « Cache save failed » du run A (probable : fichiers de cache absents, non vérifié).

• **Hygiène (Mathis) :** voir `docs/STATE.md` §4.
