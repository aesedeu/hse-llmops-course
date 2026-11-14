"""FastAPI app: chat with the agent + upload files into Qdrant.

Endpoints:
    POST /chat    {message} -> {answer, route, sources}
    POST /ingest  (multipart file) -> {source, chunks}
    GET  /documents -> list of ingested document names
    GET  /health

Routing/RAG decisions are logged to /app/logs/agent.log inside the container.
"""

import shutil
import tempfile
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from langchain_core.messages import HumanMessage
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel

from app.agent import build_graph
from app.config import MODEL_NAME
from app.embeddings import warmup as warmup_embeddings
from app.ingest import ingest_file
from app.llm_factory import probe_llm
from app.logging_setup import get_logger
from app.qdrant_store import clear_collection, list_documents

log = get_logger("agent.api")


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None  # omit to start a new conversation


class ChatResponse(BaseModel):
    answer: str
    route: str
    sources: list[dict]
    session_id: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Hard gate: the LLM must be reachable, otherwise abort startup (the app
    # won't start). Soft probe = one 1-token completion through LiteLLM.
    try:
        log.info("checking LLM availability: %s", MODEL_NAME)
        probe_llm()
        log.info("LLM OK: %s", MODEL_NAME)
    except Exception as exc:
        log.error("LLM '%s' НЕДОСТУПНА — старт прерван: %s", MODEL_NAME, str(exc)[:400])
        raise RuntimeError(f"LLM '{MODEL_NAME}' unavailable: {exc}") from exc

    # Load the embedding model at startup (downloads once into the hf_cache
    # volume, so slow connections pay the cost here, not on the first request).
    try:
        log.info("loading embedding model (may download on first run)...")
        dim = warmup_embeddings()
        log.info("embedding model ready (dim=%d)", dim)
    except Exception as exc:  # keep the API up even if the download failed
        log.warning("embedding model not ready at startup: %s", exc)

    # In-memory memory: conversations are kept per session_id while the process
    # runs (lost on restart). Swap for PostgresSaver to make it durable.
    app.state.graph = build_graph(checkpointer=InMemorySaver())
    log.info("API started; agent graph compiled (in-memory checkpointer)")
    yield


app = FastAPI(title="Agentic RAG (lightweight)", lifespan=lifespan)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/documents")
def documents() -> dict:
    """Documents currently in Qdrant (used as the RAG search context)."""
    return {"documents": list_documents()}


@app.delete("/collection")
def clear() -> dict:
    """Clear the whole knowledge base (drop the Qdrant collection)."""
    log.info("CLEAR collection requested")
    clear_collection()
    return {"documents": list_documents()}


@app.post("/chat", response_model=ChatResponse)
def chat(req: ChatRequest) -> ChatResponse:
    session_id = req.session_id or str(uuid.uuid4())
    log.info("CHAT request (session=%s): %r", session_id, req.message)
    result = app.state.graph.invoke(
        {"messages": [HumanMessage(content=req.message)], "route": "", "route_reason": "", "sources": []},
        config={"configurable": {"thread_id": session_id}},  # MemorySaver keys memory by this
    )
    return ChatResponse(
        answer=result["messages"][-1].content,
        route=result["route"],
        sources=result.get("sources", []),
        session_id=session_id,
    )


@app.post("/ingest")
def ingest(file: UploadFile) -> dict:
    """Upload a PDF; it is chunked, embedded and stored in Qdrant. PDF only."""
    source = Path(file.filename or "upload").name
    if not source.lower().endswith(".pdf"):
        raise HTTPException(status_code=400, detail="Только PDF-файлы поддерживаются.")
    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
        shutil.copyfileobj(file.file, tmp)
        tmp_path = Path(tmp.name)
    try:
        chunks = ingest_file(tmp_path, source)
    finally:
        tmp_path.unlink(missing_ok=True)
    if chunks == 0:
        raise HTTPException(status_code=422, detail="Не удалось извлечь текст (скан без OCR?).")
    return {"source": source, "chunks": chunks, "documents": list_documents()}
