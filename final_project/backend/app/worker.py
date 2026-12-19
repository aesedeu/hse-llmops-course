import asyncio
import traceback
from uuid import uuid5

import httpx
import pymupdf

from .db import cfg, query
from .rag import collection, files, request, remove_vectors


class InvalidPDF(Exception):
    pass


async def process(doc):
    uid = doc["id"]
    await query(
        "UPDATE documents SET status='processing',progress=2,note='' WHERE id=:i", i=uid
    )
    with pymupdf.open(files / f"{uid}.pdf") as pdf:
        if pdf.needs_pass or len(pdf) > 1500:
            raise InvalidPDF("PDF защищён паролем или содержит больше 1500 страниц")
        pages = []
        size = 0
        for page in pdf:
            text = page.get_text(sort=True).strip()
            size += len(text)
            if size > 6000000:
                raise InvalidPDF("Слишком много текста. Разделите документ на части.")
            pages.append(text)
    if not any(pages):
        raise InvalidPDF("Нет текстового слоя. Для сканов требуется OCR.")
    chunks = await request(cfg.embedding_url + "/chunks", pages)
    if not chunks:
        raise InvalidPDF("Нет текста для индексации")
    async with httpx.AsyncClient() as client:
        state = await client.get(collection)
        if state.status_code == 404:
            await request(
                collection, {"vectors": {"size": 384, "distance": "Cosine"}}, "PUT"
            )
        else:
            state.raise_for_status()
    for start in range(0, len(chunks), 8):
        batch = chunks[start : start + 8]
        if not await query(
            "UPDATE documents SET status='embedding',progress=:p WHERE id=:i RETURNING id",
            i=uid,
            p=5 + int(start / len(chunks) * 94),
        ):
            break
        vectors = await request(
            cfg.embedding_url + "/embed", ["passage: " + c["text"] for c in batch]
        )
        points = [
            {
                "id": str(uuid5(uid, str(n))),
                "vector": vector,
                "payload": dict(
                    chunk,
                    chat_id=str(doc["chat_id"]),
                    document_id=str(uid),
                    filename=doc["filename"],
                    chunk_index=n,
                ),
            }
            for n, (chunk, vector) in enumerate(zip(batch, vectors, strict=True), start)
        ]
        await request(collection + "/points?wait=true", {"points": points}, "PUT")
    skipped = pages.count("")
    if not await query(
        "UPDATE documents SET status='ready',progress=100,note=:note WHERE id=:i RETURNING id",
        i=uid,
        note=f"Пропущено страниц без текста: {skipped}" if skipped else "",
    ):
        await remove_vectors(uid)


async def work():
    jobs = await query("""UPDATE document_jobs SET attempts=attempts+1,available_at=now()+interval '1 hour'
        WHERE document_id=(SELECT document_id FROM document_jobs WHERE available_at<=now()
        ORDER BY available_at LIMIT 1 FOR UPDATE SKIP LOCKED) RETURNING *""")
    if not jobs:
        await asyncio.sleep(1)
        return
    job = jobs[0]
    uid = job["document_id"]
    try:
        docs = await query("SELECT * FROM documents WHERE id=:i", i=uid)
        if docs:
            await process(docs[0])
    except Exception as exc:
        traceback.print_exc()
        if job["attempts"] < 4 and not isinstance(exc, InvalidPDF):
            await query(
                "UPDATE document_jobs SET available_at=now()+interval '10 seconds' WHERE document_id=:i",
                i=uid,
            )
            return
        note = (
            str(exc)
            if isinstance(exc, InvalidPDF)
            else "Ошибка индексации. Проверьте PDF, embeddings и Qdrant."
        )
        await query(
            "UPDATE documents SET status='failed',note=:note WHERE id=:i",
            i=uid,
            note=note,
        )
    await query("DELETE FROM document_jobs WHERE document_id=:i", i=uid)


async def main():
    await query("UPDATE document_jobs SET available_at=now()")
    while True:
        try:
            await work()
        except Exception:
            traceback.print_exc()
            await asyncio.sleep(5)


asyncio.run(main())
