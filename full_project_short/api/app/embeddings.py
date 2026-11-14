"""Local embeddings via sentence-transformers (multilingual e5).

Loaded in-process (this is the lightweight variant — no separate service).
Must match the model/prefixes used to ingest documents into Qdrant.
"""

from functools import lru_cache

from sentence_transformers import SentenceTransformer

from app.config import EMBEDDINGS_DEVICE, EMBEDDINGS_MODEL, PASSAGE_PREFIX, QUERY_PREFIX


@lru_cache(maxsize=1)
def _model() -> SentenceTransformer:
    return SentenceTransformer(EMBEDDINGS_MODEL, device=EMBEDDINGS_DEVICE or None)


def embed_texts(texts: list[str]) -> list[list[float]]:
    if not texts:
        return []
    inputs = [PASSAGE_PREFIX + t for t in texts]
    vectors = _model().encode(inputs, normalize_embeddings=True, convert_to_numpy=True)
    return [v.tolist() for v in vectors]


def embed_query(text: str) -> list[float]:
    vector = _model().encode(
        QUERY_PREFIX + text, normalize_embeddings=True, convert_to_numpy=True
    )
    return vector.tolist()


def embedding_dim() -> int:
    return _model().get_sentence_embedding_dimension()


def warmup() -> int:
    """Load (and download if needed) the model. Called at API startup so the
    download happens once, not on the first request. Cached in the hf_cache volume."""
    return _model().get_sentence_embedding_dimension()
