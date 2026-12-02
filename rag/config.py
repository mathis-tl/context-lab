"""Constantes du pipeline RAG (jalon M1b : chunking, embeddings, évaluation)."""

from pathlib import Path

# Corpus et questions par défaut
DEFAULT_PAGES_PATH = Path("data/corpus/pages.jsonl")
DEFAULT_QUESTIONS_PATH = Path("data/questions.json")
DEFAULT_INDEX_DIR = Path("results/index")

# Option C : modèles d'embeddings à contexte long (gemma retenu pour M1)
OPTION_C_MODELS = {
    "gemma": {
        "model": "google/embeddinggemma-300m",
        "dim": 768,
        "max_tokens": 2048,
        "query_prefix": "task: search result | query: ",
        "doc_prefix": "title: none | text: ",
    },
    "e5": {
        "model": "intfloat/multilingual-e5-large",
        "dim": 1024,
        "max_tokens": 512,
        "query_prefix": "query: ",
        "doc_prefix": "passage: ",
    },
}

# Embeddings (fastembed dans GitHub Actions uniquement ; FakeEmbedder 16D en local)
EMBEDDING_MODEL = OPTION_C_MODELS["gemma"]["model"]
EMBEDDING_DIM = OPTION_C_MODELS["gemma"]["dim"]
EMBEDDING_MAX_TOKENS = OPTION_C_MODELS["gemma"]["max_tokens"]
EMBEDDING_QUERY_PREFIX = OPTION_C_MODELS["gemma"]["query_prefix"]
EMBEDDING_DOC_PREFIX = OPTION_C_MODELS["gemma"]["doc_prefix"]
EMBEDDING_CACHE_DIR = ".cache/fastembed"
FAKE_EMBEDDING_DIM = 16
WINDOW_TOKENS = 128
WINDOW_OVERLAP = 32
MAX_TEXTS = 3000

# Variantes de découpage en chunks
FIXED_SIZES = (400, 800, 1600)
FIXED_OVERLAP = 120

STRUCTURE_SPLIT_LEVEL = 2
STRUCTURE_MAX_CHARS = 1600
STRUCTURE_MIN_CHARS = 150

VARIANTS = ("fixed-400", "fixed-800", "fixed-1600", "structure")

# Évaluation retrieval (recall@k, bootstrap 95 % et critère de bascule)
KS = (1, 3, 5, 10)
BOOTSTRAP_RESAMPLES = 1000
BOOTSTRAP_SEED = 0
SWITCH_MIN_DIFF = 0.10
SWITCH_MIN_BEST_RECALL = 0.80
