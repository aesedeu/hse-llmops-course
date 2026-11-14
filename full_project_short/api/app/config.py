"""Configuration. Defaults use Docker service names; override via environment."""

import os


# --- Chat LLM (through the LiteLLM proxy -> host vLLM) ---
MODEL_NAME = os.getenv("MODEL_NAME", "unsloth/Qwen3.6-35B-A3B-UD-MLX-4bit")
BASE_URL = os.getenv("OPENAI_BASE_URL", "http://litellm:4000/v1")
API_KEY = os.getenv("OPENAI_API_KEY", "sk-1234")

# --- Embeddings (local sentence-transformers, multilingual e5) ---
EMBEDDINGS_MODEL = os.getenv("EMBEDDINGS_MODEL", "intfloat/multilingual-e5-base")
EMBEDDINGS_DEVICE = os.getenv("EMBEDDINGS_DEVICE", "")  # "" = auto (cpu in container)
QUERY_PREFIX = os.getenv("EMBEDDINGS_QUERY_PREFIX", "query: ")
PASSAGE_PREFIX = os.getenv("EMBEDDINGS_PASSAGE_PREFIX", "passage: ")

# --- Qdrant ---
QDRANT_URL = os.getenv("QDRANT_URL", "http://qdrant:6333")
QDRANT_COLLECTION = os.getenv("QDRANT_COLLECTION", "documents")

# --- Retrieval ---
RELEVANCE_THRESHOLD = float(os.getenv("RELEVANCE_THRESHOLD", "0.80"))
SEARCH_TOP_K = int(os.getenv("SEARCH_TOP_K", "5"))

# --- Chunking (for file ingestion) ---
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "150"))

# --- Decision logs (written to a file inside the container) ---
LOG_FILE = os.getenv("LOG_FILE", "/app/logs/agent.log")
