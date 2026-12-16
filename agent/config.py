"""Configuration de l'agent LangGraph et constantes de budget (jalon M2)."""

from pathlib import Path

# Changer de fournisseur ou de modèle = modifier ce dictionnaire (1 ligne pour le modèle).
AGENT_LLM = {
    "provider": "gemini",
    "model": "gemini-3.5-flash-lite",
    "url_base": "https://generativelanguage.googleapis.com/v1beta",
    "secret_env": "GEMINI_API_KEY",
    "rpm": 15,
    "rpd": 500,
    "temperature": 0.0,
    "max_output_tokens": 1024,
}
AGENT_MODEL_REPLI = "gemini-3.1-flash-lite"
LLM_RETRY_BACKOFFS = (5.0, 10.0, 20.0, 40.0)
# Plafond absolu d'une attente avant réessai (Retry-After ou palier), en secondes.
MAX_RETRY_WAIT_S = 120.0
# Nombre maximal de réessais sur erreur réseau ou délai (statut 0) : un délai coûte jusqu'à 60 s.
MAX_NETWORK_RETRIES = 2

# Valeurs par défaut de M2 (le choix final de taille de chunk reste à M5).
AGENT_VARIANT = "fixed-1600"
AGENT_K = 5
MAX_TOURS = 2
MAX_CALLS_PER_QUESTION = 5
ESTIMATED_TOKENS_PER_CALL = 3500
POLITIQUES_CONTEXTE = ("aucune", "evaluer-m5", "fusion", "fusion-2")
SEUIL_PERT_EVALUER = 0.08

DEFAULT_DEADLINE_SECONDS = 780.0
DEFAULT_MAX_CALLS = 200
DEFAULT_AGENT_OUT_DIR = Path("results/agent-run")
DEFAULT_LLM_CACHE_PATH = Path(".cache/llm.json")
DEFAULT_VECTOR_CACHE_PATH = Path(".cache/vectors.json")
DEFAULT_INDEX_DIR = Path("results/agent-index")
