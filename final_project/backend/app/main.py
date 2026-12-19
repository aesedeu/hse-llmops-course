import asyncio
import hashlib
import json
import logging
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

import httpx
from fastapi import FastAPI, UploadFile, HTTPException, APIRouter
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import text

from .agent import generate
from .db import cfg, engine, query
from .rag import files, remove_vectors


@asynccontextmanager
async def lifespan(app):
    await query("UPDATE messages SET status='cancelled' WHERE status='streaming'")
    yield
    await engine.dispose()


app = FastAPI(lifespan=lifespan)
api = APIRouter(prefix="/api")
runs = {}
busy = set()


class Title(BaseModel):
    title: str = Field(min_length=1, max_length=150)


class Prompt(BaseModel):
    content: str = Field(min_length=1, max_length=40000)
    retry: bool = False


async def one(sql, **params):
    rows = await query(sql, **params)
    if not rows:
        raise HTTPException(404, "Запись не найдена")
    return rows[0]


@api.get("/health")
async def health():
    await query("SELECT 1")
    return {
        "model": cfg.litellm_model,
        "configured": bool(cfg.litellm_api_key and cfg.litellm_model),
    }


@api.get("/chats")
async def chats():
    return await query("SELECT * FROM chats ORDER BY updated_at DESC")


@api.post("/chats")
async def create():
    return await one("INSERT INTO chats DEFAULT VALUES RETURNING *")


@api.patch("/chats/{cid}")
async def rename(cid: UUID, data: Title):
    return await one(
        "UPDATE chats SET title=:t WHERE id=:c RETURNING *", t=data.title, c=cid
    )


@api.get("/chats/{cid}/messages")
async def messages(cid: UUID):
    return await query(
        """SELECT m.*,
        coalesce((SELECT json_agg(json_build_object('document_id',d.id,'filename',d.filename,'page',s.page,'num',s.num)
        ORDER BY s.num) FROM message_sources s JOIN documents d ON d.id=s.document_id
        WHERE s.message_id=m.id),'[]') AS sources,
        (SELECT sum(hits) FROM tool_calls WHERE message_id=m.id) AS hits
        FROM messages m WHERE chat_id=:c ORDER BY created_at""",
        c=cid,
    )


@api.get("/chats/{cid}/documents")
async def documents(cid: UUID):
    return await query(
        "SELECT id,filename,status,progress,note FROM documents WHERE chat_id=:c ORDER BY filename",
        c=cid,
    )


@api.post("/chats/{cid}/documents")
async def upload(cid: UUID, file: UploadFile):
    await one("SELECT id FROM chats WHERE id=:c", c=cid)
    data = await file.read(50 * 1024 * 1024 + 1)
    if len(data) > 50 * 1024 * 1024:
        raise HTTPException(413, "Максимальный размер файла — 50 МБ")
    if b"%PDF-" not in data[:1024]:
        raise HTTPException(400, "Выберите PDF-файл")
    uid = uuid4()
    path = files / f"{uid}.pdf"
    path.write_bytes(data)
    try:
        async with engine.begin() as conn:
            doc = (
                await conn.execute(
                    text("""INSERT INTO documents(id,chat_id,filename,sha)
                VALUES(:i,:c,:n,:s) ON CONFLICT(chat_id,sha) DO NOTHING RETURNING id"""),
                    dict(
                        i=uid,
                        c=cid,
                        n=Path(file.filename or "document.pdf").name,
                        s=hashlib.sha256(data).hexdigest(),
                    ),
                )
            ).first()
            if not doc:
                raise HTTPException(409, "Этот PDF уже добавлен")
            await conn.execute(
                text("INSERT INTO document_jobs(document_id) VALUES(:i)"), dict(i=uid)
            )
    except BaseException:
        path.unlink(missing_ok=True)
        raise
    return {"id": uid}


@api.get("/documents/{uid}/file")
async def pdf(uid: UUID):
    doc = await one("SELECT * FROM documents WHERE id=:i", i=uid)
    return FileResponse(
        files / f"{uid}.pdf",
        media_type="application/pdf",
        filename=doc["filename"],
        content_disposition_type="inline",
    )


@api.delete("/documents/{uid}")
async def delete_doc(uid: UUID):
    doc = await one("SELECT chat_id FROM documents WHERE id=:i", i=uid)
    if doc["chat_id"] in busy:
        raise HTTPException(409, "Дождитесь завершения ответа")
    try:
        await remove_vectors(uid)
    except httpx.HTTPError:
        raise HTTPException(503, "Qdrant недоступен. Повторите удаление позже.")
    await query("DELETE FROM documents WHERE id=:i", i=uid)
    (files / f"{uid}.pdf").unlink(missing_ok=True)


@api.delete("/chats/{cid}")
async def delete_chat(cid: UUID):
    if cid in busy:
        raise HTTPException(409, "Сначала остановите генерацию")
    for doc in await documents(cid):
        await delete_doc(doc["id"])
    await query("DELETE FROM chats WHERE id=:c", c=cid)


@api.post("/runs/{mid}/cancel")
async def cancel(mid: UUID):
    if mid in runs:
        runs[mid].cancel()
    return {"id": mid}


async def save(mid, result, status):
    async with engine.begin() as conn:
        await conn.execute(
            text("""UPDATE messages SET content=:body,status=:status,usage=CAST(:u AS jsonb)
            WHERE id=:i"""),
            dict(
                body=result["content"],
                status=status,
                u=json.dumps(result["usage"]),
                i=mid,
            ),
        )
        for num, src in enumerate(result["sources"], 1):
            await conn.execute(
                text("""INSERT INTO message_sources(message_id,document_id,page,num)
                SELECT :i,id,:p,:n FROM documents WHERE id=:d"""),
                dict(i=mid, d=UUID(src["document_id"]), p=src["page"], n=num),
            )


async def stream_events(cid, mid):
    events = asyncio.Queue()
    result = {"content": "", "sources": [], "usage": {}}

    def emit(event, data):
        events.put_nowait(
            f"event: {event}\ndata: {json.dumps(data,ensure_ascii=False)}\n\n"
        )

    async def run():
        emit("run_started", str(mid))
        status = "done"
        try:
            await generate(cid, mid, emit, result)
        except asyncio.CancelledError:
            status = "cancelled"
        except Exception as exc:
            status = "failed"
            logging.warning("Generation failed: %s", type(exc).__name__)
            emit(
                "error",
                "Ошибка поиска по PDF. Проверьте Qdrant и embeddings."
                if isinstance(exc, httpx.HTTPError)
                else "Ошибка генерации. Проверьте LiteLLM, имя модели и ключ.",
            )
        finally:
            runs.pop(mid, None)
            try:
                await save(mid, result, status)
                emit("sources", result["sources"])
                emit("usage", result["usage"])
                emit("done", status)
            finally:
                events.put_nowait(None)
                busy.discard(cid)

    task = asyncio.create_task(run())
    runs[mid] = task
    try:
        while True:
            try:
                event = await asyncio.wait_for(events.get(), 15)
            except TimeoutError:
                yield ": ping\n\n"
                continue
            if event is None:
                break
            yield event
    finally:
        if not task.done() and mid in runs:
            task.cancel()


@api.post("/chats/{cid}/stream")
async def stream(cid: UUID, data: Prompt):
    if not (cfg.litellm_api_key and cfg.litellm_model):
        raise HTTPException(
            503,
            "Заполните LITELLM_API_KEY и LITELLM_MODEL в .env и пересоздайте backend.",
        )
    if cid in busy:
        raise HTTPException(409, "Генерация уже идёт")
    busy.add(cid)
    mid = uuid4()
    try:
        async with engine.begin() as conn:
            row = await conn.execute(
                text("""UPDATE chats SET updated_at=now(),
                title=CASE WHEN title='Новый чат' THEN :title ELSE title END WHERE id=:c RETURNING id"""),
                dict(c=cid, title=data.content[:50]),
            )
            if not row.first():
                raise HTTPException(404, "Чат не найден")
            if data.retry:
                previous = (
                    await conn.execute(
                        text("""SELECT id,role,content FROM messages
                    WHERE chat_id=:c ORDER BY created_at DESC LIMIT 2"""),
                        dict(c=cid),
                    )
                ).all()
                if (
                    len(previous) != 2
                    or previous[0].role != "assistant"
                    or previous[1].content != data.content
                ):
                    raise HTTPException(409, "Обновите диалог")
                await conn.execute(
                    text("DELETE FROM messages WHERE id=:i"), dict(i=previous[0].id)
                )
            else:
                await conn.execute(
                    text(
                        "INSERT INTO messages(chat_id,role,content) VALUES(:c,'user',:body)"
                    ),
                    dict(c=cid, body=data.content),
                )
            await conn.execute(
                text("""INSERT INTO messages(id,chat_id,role,model,status)
                VALUES(:i,:c,'assistant',:model,'streaming')"""),
                dict(i=mid, c=cid, model=cfg.litellm_model),
            )
    except BaseException:
        busy.discard(cid)
        raise
    return StreamingResponse(
        stream_events(cid, mid),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


app.include_router(api)
