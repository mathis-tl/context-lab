# HANDOFF DE TRANSITION ($N-1 \rightarrow N$)

Mis à jour : 2026-12-03 (fin d'exécution ticket M2-fix3 sur `m2-agent`).



## 1. Ce qui s'est passé

• **Branche `m2-agent` (commit `14af712`, M2-fix2 commité) + ticket M2-fix3 exécuté (sans commit) :**
  - `agent/config.py` ajoute `MAX_RETRY_WAIT_S = 120.0` (plafond absolu d'une attente avant réessai, en secondes).
  - `agent/llm.py::_call_real_with_retry` borne `delay = min(self._retry_delay(...), MAX_RETRY_WAIT_S)` et lève `DeadlineReached` avant `self.sleep(delay)` si `self.deadline is not None` et `self.clock() + delay >= self.deadline`, sans écrire dans le cache.
  - Docstrings françaises mises à jour sur `_retry_delay`, `_call_real_with_retry` et `generate` (`Piège`).
  - `tests/test_agent_llm.py` ajoute les 4 tests exigés (`test_retry_after_depasse_echeance_leve_deadline`, `test_attente_palier_depasse_echeance_leve_deadline`, `test_retry_after_plafonne_sans_echeance`, `test_retry_after_sous_echeance_attend`).

• **Vérification :** `bash .claude/check.sh` vert (`242 passed, 4 skipped`), commande ciblée verte (`8 passed, 3 skipped, 235 deselected`), `.venv` = `73M`.



## 2. Points en suspens

• **Non commité sur `m2-agent` :** modifications M2-fix3 en attente de revue et commit par Opus.

• **Non vérifié :** comportement réel de `gemini-3.5-flash-lite` sur prompts longs de l'agent, quotas 3.5 dans la console AI Studio, taux de JSON lisible (H3), relance à 0 appel dans Actions (H5).
