import uvicorn

import json
import time
import httpx
from prometheus_fastapi_instrumentator import Instrumentator
from prometheus_client import Counter, Histogram, Info, Gauge, REGISTRY

from core.config import settings
from core.client import client
from src.auth import verify_token
from src.logger_config import logger
from src.input_classes import GenerationRequest
from api.startup import startup_checkup

from fastapi import Body, Depends, FastAPI, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse

# routers
from api.generation import generation_router


app = FastAPI(
    root_path="/",
    title="demo",
    version="0.1",
    description="demo description (authorization required)",
    lifespan=startup_checkup,
)
app.include_router(generation_router)

Instrumentator(
    excluded_handlers=["/llm_metrics"]
).instrument(app).expose(app)

app.add_middleware(
    CORSMiddleware,
    # allow_origins=["http://localhost"],  # или ["*"] для разрешения всех
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get(
    "/llm_metrics",
    tags=["tech"],
    summary="Метрики работы LLM",
)
async def metrics():
    async with httpx.AsyncClient(timeout=None, headers=settings.llm_headers) as client:
        response = await client.get(f"{settings.LLM_RAW}/metrics")
        response.raise_for_status()

    return PlainTextResponse(content=response.text)


@app.get(
    "/models",
    tags=["tech"],
    summary="Доступный LLM",
)
async def metrics():
    logger.info("/models")
    async with httpx.AsyncClient(timeout=None, headers=settings.llm_headers) as client:
        response = await client.get(f"{settings.LLM_RAW}/v1/models")
        response.raise_for_status()

    return PlainTextResponse(content=response.text)


@app.get(
    "/healthcheck",
    tags=["tech"],
    summary="Состояние доступности API",
)
async def healthcheck():
    logger.info("/healthcheck")
    return JSONResponse(content={"health": "ready"}, status_code=status.HTTP_200_OK)


if __name__ == "__main__":
    uvicorn.run(
        app="main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=True
    )
