import httpx
from fastapi import FastAPI
from contextlib import asynccontextmanager

from src.logger_config import logger
from core.config import settings

@asynccontextmanager
async def startup_checkup(app: FastAPI):
    """Initialize connections on startup"""
    logger.info(settings.LLM_RAW)

    # Initialize model info
    try:
        import subprocess

        result = subprocess.run(
            ["uv", "pip", "show", "fastapi"], capture_output=True, text=True
        )
        if result.returncode == 0:
            logger.info(
                f'FastAPI version: {result.stdout.split("\n")[1].split(": ")[1]}'
            )
    except:
        logger.warning(f"FastAPI version: unknown")

    try:
        async with httpx.AsyncClient(timeout=None, headers=settings.llm_headers) as client:
            response = await client.get(f"{settings.LLM_RAW}/v1/models")
            response.raise_for_status()  # 401 = не тот LLM_API_KEY, connection error = не тот LLM_RAW
            logger.info(
                f"Connected vLLM model: '{response.json()['data'][0]['id']}' at '{settings.LLM_RAW}'"
            )
    except Exception:
        logger.warning(f"Failed to check vLLM model at '{settings.LLM_RAW}' (LLM-сервер запущен? LLM_RAW / LLM_API_KEY верны?)")
        raise

    yield
    """Close connections on shutdown"""
