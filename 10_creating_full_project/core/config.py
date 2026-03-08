import logging
import os
from typing import Annotated

import pydantic
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DEV_MODE: bool = os.getenv("DEV_MODE", True)
    CONSOLE_LLM: bool = os.getenv("CONSOLE_LLM", True)
    AUTH_TOKEN: str = "qwe"
    LOGGING: Annotated[str, pydantic.SkipValidation] = logging.INFO

    SYSTEM_PROMPT: str = "You're helpful AI assistant"

    # LLM config
    MODEL_NAME: str = os.getenv("MODEL_NAME", "Qwen/Qwen3-1.7B") # захардкодим руками имя модели
    if not MODEL_NAME:
        raise RuntimeError("Не указана обязательная переменная окружения MODEL_NAME")
    LIMIT_EXTRACTION_HISTORY: int = 5
    MAX_TOKENS: pydantic.SkipValidation = os.getenv("MAX_TOKENS", 1024)
    TEMPERATURE: float = os.getenv("TEMPERATURE", 0.7)

    # LLM Server configuration
    if CONSOLE_LLM:
        # если API в CLI на хосте
        # LLM_SERVER_URL: str = "http://localhost:8080/v1/chat/completions"
        # LLM_RAW: str = "http://localhost:8080"

        # если API в докер-контейнере
        LLM_SERVER_URL: str = "http://host.docker.internal:8080/v1/chat/completions"
        LLM_RAW: str = "http://host.docker.internal:8080"
    else:
        LLM_SERVER_URL: str = "http://vllm:8080/v1/chat/completions"
        LLM_RAW: str = "http://vllm:8080"

    # FastAPI configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = os.getenv("PORT", 8000)

    class Config:
        env_file = ".env"


settings = Settings()
