from pathlib import Path
import httpx
from .db import cfg, query

collection = f"{cfg.qdrant_url}/collections/{cfg.qdrant_collection}"
files = Path("/documents")


async def request(url, data, method="POST", missing_ok=False):
    async with httpx.AsyncClient(timeout=120) as client:
        response = await client.request(method, url, json=data)
        if response.status_code == 404 and missing_ok:
            return
        response.raise_for_status()
        return response.json()


async def remove_vectors(doc_id):
    await request(
        collection + "/points/delete?wait=true",
        {"filter": {"must": [{"key": "document_id", "match": {"value": str(doc_id)}}]}},
        missing_ok=True,
    )


async def search(chat_id, phrase, count):
    docs = await query(
        "SELECT id FROM documents WHERE chat_id=:c AND status='ready'", c=chat_id
    )
    if not docs:
        return []
    (vector,) = await request(cfg.embedding_url + "/embed", ["query: " + phrase])
    result = await request(
        collection + "/points/search",
        {
            "vector": vector,
            "limit": min(max(count, 1), 10),
            "with_payload": True,
            "filter": {
                "must": [
                    {"key": "chat_id", "match": {"value": str(chat_id)}},
                    {
                        "key": "document_id",
                        "match": {"any": [str(d["id"]) for d in docs]},
                    },
                ]
            },
        },
    )
    return [p["payload"] for p in result["result"]]
