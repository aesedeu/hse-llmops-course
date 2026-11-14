"""Qdrant helpers: collection lifecycle, upsert, search, document listing."""

from functools import lru_cache

from qdrant_client import QdrantClient
from qdrant_client.http import models as qm

from app.config import QDRANT_COLLECTION, QDRANT_URL


@lru_cache(maxsize=1)
def get_client() -> QdrantClient:
    return QdrantClient(url=QDRANT_URL, check_compatibility=False)


def ensure_collection(vector_size: int) -> None:
    client = get_client()
    if client.collection_exists(QDRANT_COLLECTION):
        return
    client.create_collection(
        collection_name=QDRANT_COLLECTION,
        vectors_config=qm.VectorParams(size=vector_size, distance=qm.Distance.COSINE),
    )
    client.create_payload_index(
        collection_name=QDRANT_COLLECTION,
        field_name="source",
        field_schema=qm.PayloadSchemaType.KEYWORD,
    )


def clear_collection() -> None:
    """Drop the whole collection (used by the "clear knowledge base" button)."""
    client = get_client()
    if client.collection_exists(QDRANT_COLLECTION):
        client.delete_collection(QDRANT_COLLECTION)


def delete_document(source: str) -> None:
    client = get_client()
    if not client.collection_exists(QDRANT_COLLECTION):
        return
    client.delete(
        collection_name=QDRANT_COLLECTION,
        points_selector=qm.FilterSelector(
            filter=qm.Filter(
                must=[qm.FieldCondition(key="source", match=qm.MatchValue(value=source))]
            )
        ),
    )


def upsert_chunks(ids: list[str], vectors: list[list[float]], payloads: list[dict]) -> None:
    client = get_client()
    points = [
        qm.PointStruct(id=pid, vector=vec, payload=payload)
        for pid, vec, payload in zip(ids, vectors, payloads)
    ]
    client.upsert(collection_name=QDRANT_COLLECTION, points=points)


def search(query_vector: list[float], top_k: int) -> list[qm.ScoredPoint]:
    client = get_client()
    if not client.collection_exists(QDRANT_COLLECTION):
        return []
    return client.query_points(
        collection_name=QDRANT_COLLECTION,
        query=query_vector,
        limit=top_k,
        with_payload=True,
    ).points


def list_documents() -> list[str]:
    client = get_client()
    if not client.collection_exists(QDRANT_COLLECTION):
        return []
    sources: set[str] = set()
    next_offset = None
    while True:
        points, next_offset = client.scroll(
            collection_name=QDRANT_COLLECTION,
            limit=256,
            offset=next_offset,
            with_payload=["source"],
            with_vectors=False,
        )
        for point in points:
            source = (point.payload or {}).get("source")
            if source:
                sources.add(source)
        if next_offset is None:
            break
    return sorted(sources)
