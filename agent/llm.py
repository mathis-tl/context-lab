"""Client LLM Gemini avec cache JSON atomique, rythme RPM, budget et reprise (M2)."""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from agent.config import (
    AGENT_LLM,
    DEFAULT_LLM_CACHE_PATH,
    ESTIMATED_TOKENS_PER_CALL,
)
from lab.quota_probe import (
    MAX_RETRIES_429,
    Reponse,
    call_with_retry,
    check_budget,
    extract_tokens,
    transport_gemini,
)
from rag.embeddings import DeadlineReached


class MaxCallsReached(Exception):
    """Exception levée lorsque le plafond --max-calls est atteint en cours de run."""


@dataclass
class LLMResult:
    """Résultat d'un appel LLM (réel ou servi par le cache).

    Entrée : text (str) ; usage (dict | None si cache) ; from_cache (bool).
    Sortie : objet immuable retourné par CachedLLMClient.generate.
    """

    text: str
    usage: dict[str, int] | None
    from_cache: bool


class FakeLLM:
    """Client LLM factice déterministe pour les tests locaux sans réseau."""

    def __init__(self, responses: Sequence[str] | Callable[[str], str]) -> None:
        """Initialise le LLM factice avec une liste de réponses ou une fonction.

        Entrée : responses (Sequence[str] ou Callable[[str], str]).
        Comment : conserve la source de réponses, un index et un compteur d'appels.
        Sortie : instance FakeLLM prête à être injectée dans CachedLLMClient.
        """
        self._responses = responses
        self._idx = 0
        self.call_count = 0
        self.prompts: list[str] = []

    def generate(self, prompt: str, params: dict[str, Any]) -> tuple[str, dict[str, int]]:
        """Produit une réponse scriptée et des compteurs de tokens factices.

        Entrée : prompt (str) ; params (dict[str, Any]).
        Comment : incrémente call_count, enregistre prompt, puis renvoie la réponse suivante
        de la séquence (ou la dernière si épuisée) ou appelle la fonction fournie.
        Sortie : tuple (text, {"prompt_tokens": int, "output_tokens": int, "total": int}).
        """
        self.call_count += 1
        self.prompts.append(prompt)
        if callable(self._responses):
            text = self._responses(prompt)
        else:
            pos = min(self._idx, len(self._responses) - 1)
            text = self._responses[pos]
            self._idx += 1
        p_tok = max(1, len(prompt) // 4)
        o_tok = max(1, len(text) // 4)
        return text, {"prompt_tokens": p_tok, "output_tokens": o_tok, "total": p_tok + o_tok}


def compute_llm_cache_key(
    provider: str,
    model: str,
    params: dict[str, Any],
    prompt: str,
) -> str:
    """Calcule l'empreinte SHA-256 d'un appel LLM pour indexer le cache disque.

    Entrée : provider (str) ; model (str) ; params (dict, trié canoniquement) ; prompt (str).
    Comment : sérialise (provider, model, params, prompt) en JSON UTF-8 canonique (sort_keys=True)
    puis calcule son empreinte SHA-256 hexadécimale.
    Sortie : str de 64 caractères hexadécimaux.
    """
    payload = json.dumps(
        [provider, model, params, prompt],
        ensure_ascii=False,
        sort_keys=True,
    )
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def load_llm_cache(path: Path) -> dict[str, dict[str, Any]]:
    """Charge le cache LLM depuis un fichier JSON sur disque.

    Entrée : path (Path) du fichier JSON.
    Comment : renvoie un dictionnaire vide si le fichier n'existe pas encore.
    Sortie : dict[str, dict] indexé par empreinte SHA-256.
    """
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_llm_cache(path: Path, cache: dict[str, dict[str, Any]]) -> None:
    """Écrit le cache LLM sur disque de façon atomique (fichier temporaire puis os.replace).

    Entrée : path (Path) cible ; cache (dict[str, dict]).
    Comment : crée le dossier parent, écrit dans un fichier temporaire du même dossier,
    synchronise sur disque puis remplace path par os.replace.
    Sortie : None.
    Piège : nettoie le fichier temporaire en cas d'erreur sans corrompre l'existant.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(cache, handle, ensure_ascii=False)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp_path, path)
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def check_llm_budget(planned_calls: int, max_calls: int) -> bool:
    """Vérifie que le nombre d'appels prévus respecte le plafond --max-calls.

    Entrée : planned_calls (int >= 0) ; max_calls (int >= 0).
    Comment : délègue à check_budget de lab/quota_probe.py avec {"total_calls": planned_calls}.
    Sortie : True si planned_calls <= max_calls, sinon False.
    """
    return check_budget({"total_calls": planned_calls}, max_calls)


def print_budget_plan(planned_calls: int, max_calls: int) -> None:
    """Affiche le plan d'appels et les jetons estimés prévus avant tout appel réel.

    Entrée : planned_calls (int >= 0) ; max_calls (int >= 0).
    Comment : affiche calls et estimated_tokens (ESTIMATED_TOKENS_PER_CALL par appel).
    Sortie : None.
    """
    est_tokens = planned_calls * ESTIMATED_TOKENS_PER_CALL
    print(
        f"Plan LLM (estimation) : calls={planned_calls}, "
        f"estimated_tokens={est_tokens}, max_calls={max_calls}"
    )


def _extract_gemini_text(body: str) -> str:
    """Extrait le texte généré depuis le JSON de réponse Gemini generateContent."""
    data = json.loads(body)
    candidates = data.get("candidates") or []
    if not candidates:
        return ""
    parts = candidates[0].get("content", {}).get("parts", [])
    return "".join(str(p.get("text", "")) for p in parts)


def _map_usage(raw_usage: dict[str, int] | None) -> dict[str, int] | None:
    """Convertit les clés de extract_tokens vers {prompt_tokens, output_tokens, total}."""
    if not raw_usage:
        return None
    return {
        "prompt_tokens": int(raw_usage.get("entree", 0)),
        "output_tokens": int(raw_usage.get("sortie", 0)),
        "total": int(raw_usage.get("total", 0)),
    }


class CachedLLMClient:
    """Client LLM unifié avec cache disque atomique, rythme RPM, échéance et plafond."""

    def __init__(
        self,
        config: dict[str, Any] | None = None,
        cache_path: Path = DEFAULT_LLM_CACHE_PATH,
        max_calls: int = 200,
        deadline: float | None = None,
        clock: Callable[[], float] | None = None,
        sleep: Callable[[float], None] | None = None,
        send: Callable[[str, str, bytes | None], Reponse] | None = None,
        env: dict[str, str] | None = None,
        fake_llm: FakeLLM | None = None,
    ) -> None:
        """Initialise le client LLM avec sa configuration, son cache et ses garde-fous.

        Entrée : config (dict, défaut AGENT_LLM) ; cache_path (Path) ; max_calls (int) ;
        deadline (float | None en secondes monotonic) ; clock et sleep (injectables) ;
        send (transport HTTP injectable) ; env (dict d'environnement) ; fake_llm (optionnel).
        Comment : charge le cache existant depuis cache_path et prépare le transport HTTP
        uniquement au besoin (si fake_llm est absent).
        Sortie : instance CachedLLMClient prête pour generate().
        """
        self.config = dict(config or AGENT_LLM)
        self.cache_path = Path(cache_path)
        self.max_calls = max_calls
        self.deadline = deadline
        self.clock = clock or time.monotonic
        self.sleep = sleep or time.sleep
        self._send = send
        self._env = os.environ if env is None else env
        self._fake_llm = fake_llm
        self.cache = load_llm_cache(self.cache_path)
        self.calls_made = 0
        self.cache_hits = 0
        self.total_usage = {"prompt_tokens": 0, "output_tokens": 0, "total": 0}
        self._last_real_call: float | None = None

    def _get_transport(self) -> Callable[[str, str, bytes | None], Reponse]:
        if self._send is not None:
            return self._send
        secret_name = self.config["secret_env"]
        api_key = self._env.get(secret_name, "")
        if not api_key:
            raise RuntimeError(f"Secret {secret_name} absent de l'environnement.")
        self._send = transport_gemini(api_key)
        return self._send

    def _call_real(self, prompt: str, params: dict[str, Any]) -> tuple[str, dict[str, int] | None]:
        if self._fake_llm is not None:
            return self._fake_llm.generate(prompt, params)

        url = f"{self.config['url_base']}/models/{self.config['model']}:generateContent"
        payload = json.dumps(
            {
                "contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {
                    "temperature": params["temperature"],
                    "maxOutputTokens": params["max_output_tokens"],
                },
            },
            ensure_ascii=False,
        ).encode("utf-8")
        send = self._get_transport()
        issue = call_with_retry(
            lambda: send("POST", url, payload),
            MAX_RETRIES_429,
            self.sleep,
        )
        rep = issue["reponse"]
        if issue["statut"] != "ok":
            raise RuntimeError(
                f"Échec appel Gemini ({issue['statut']}, HTTP {rep.status}, 429={issue['nb_429']})."
            )
        text = _extract_gemini_text(rep.corps)
        usage = _map_usage(extract_tokens(rep.corps))
        return text, usage

    def generate(self, prompt: str) -> LLMResult:
        """Exécute un appel LLM ou le sert depuis le cache si l'empreinte existe.

        Entrée : prompt (str) complet envoyé au modèle.
        Comment : 1) calcule l'empreinte ; 2) si présente dans self.cache, incrémente
        cache_hits et renvoie sans pause ni appel réseau (usage=None) ; 3) sinon vérifie
        deadline et max_calls, respecte la pause minimale de 60/rpm secondes depuis le
        dernier appel réel, appelle le modèle, sauve le cache atomiquement et met à jour
        calls_made et total_usage.
        Sortie : LLMResult(text, usage, from_cache).
        Piège : lève DeadlineReached ou MaxCallsReached avant d'envoyer un appel réel.
        """
        params = {
            "temperature": self.config["temperature"],
            "max_output_tokens": self.config["max_output_tokens"],
        }
        key = compute_llm_cache_key(
            self.config["provider"],
            self.config["model"],
            params,
            prompt,
        )
        if key in self.cache:
            self.cache_hits += 1
            return LLMResult(text=self.cache[key]["text"], usage=None, from_cache=True)

        if self.deadline is not None and self.clock() >= self.deadline:
            raise DeadlineReached("Échéance atteinte avant appel LLM.")
        if self.calls_made >= self.max_calls:
            raise MaxCallsReached(f"Plafond de {self.max_calls} appels atteint.")

        min_interval = 60.0 / float(self.config["rpm"])
        if self._last_real_call is not None:
            elapsed = self.clock() - self._last_real_call
            if elapsed < min_interval:
                self.sleep(min_interval - elapsed)

        text, usage = self._call_real(prompt, params)
        self._last_real_call = self.clock()
        self.calls_made += 1
        if usage:
            self.total_usage["prompt_tokens"] += usage.get("prompt_tokens", 0)
            self.total_usage["output_tokens"] += usage.get("output_tokens", 0)
            self.total_usage["total"] += usage.get("total", 0)

        self.cache[key] = {"text": text}
        save_llm_cache(self.cache_path, self.cache)
        return LLMResult(text=text, usage=usage, from_cache=False)
