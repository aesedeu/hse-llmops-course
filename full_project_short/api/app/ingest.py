"""Ingest a document into Qdrant: read -> chunk -> embed -> upsert.

Used by the POST /ingest endpoint (file upload). Currently supports PDF and
plain-text files.
"""

import uuid
from pathlib import Path

from langchain_text_splitters import RecursiveCharacterTextSplitter
from pypdf import PdfReader

from app.config import CHUNK_OVERLAP, CHUNK_SIZE
from app.embeddings import embed_texts, embedding_dim
from app.logging_setup import get_logger
from app.qdrant_store import delete_document, ensure_collection, upsert_chunks

log = get_logger("agent.ingest")


def _read_pages(path: Path) -> list[tuple[int, str]]:
    """Return (page_number, text) pairs. PDFs keep page numbers; text files = 1 page."""
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        pages = []
        for index, page in enumerate(reader.pages, start=1):
            text = (page.extract_text() or "").strip()
            if text:
                pages.append((index, text))
        return pages
    text = path.read_text(encoding="utf-8", errors="ignore").strip()
    return [(1, text)] if text else []


def _chunk(pages: list[tuple[int, str]], source: str) -> list[dict]:
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " ", ""],
    )
    chunks: list[dict] = []
    for page_number, page_text in pages:
        for piece in splitter.split_text(page_text):
            piece = piece.strip()
            if piece:
                chunks.append(
                    {"text": piece, "source": source, "page": page_number, "chunk_index": len(chunks)}
                )
    return chunks


def ingest_file(path: Path, source: str) -> int:
    """Ingest a file into Qdrant. Returns the number of chunks stored."""
    log.info("ingest start: source=%s", source)
    pages = _read_pages(path)
    if not pages:
        log.info("ingest: no extractable text in %s", source)
        return 0

    chunks = _chunk(pages, source)
    ensure_collection(embedding_dim())
    delete_document(source)  # replace previous version of the same file
    vectors = embed_texts([c["text"] for c in chunks])
    ids = [str(uuid.uuid4()) for _ in chunks]
    upsert_chunks(ids, vectors, chunks)
    log.info("ingest done: source=%s pages=%d chunks=%d", source, len(pages), len(chunks))
    return len(chunks)
