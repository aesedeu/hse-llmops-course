import logging
import os
from typing import Annotated

import pydantic
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    DEV_MODE: bool = os.getenv("DEV_MODE", True)
    AUTH_TOKEN: str = "qwe"
    LOGGING: Annotated[str, pydantic.SkipValidation] = logging.INFO

    SYSTEM_PROMPT: str = "You're helpful AI assistant"

    # LLM config
    MODEL_NAME: str = os.getenv("MODEL_NAME", "Qwen/Qwen3-1.7B") # захардкодим руками имя модели
    if not MODEL_NAME:
        raise RuntimeError("Не указана обязательная переменная окружения MODEL_NAME")
    MAX_TOKENS: pydantic.SkipValidation = os.getenv("MAX_TOKENS", 1024)
    TEMPERATURE: float = os.getenv("TEMPERATURE", 0.7)

    # LLM Server configuration.
    # Значения по умолчанию переопределяются переменными окружения / файлом .env
    # (BaseSettings читает env автоматически по имени поля), см. .env.example:
    #   - LLM-сервер на хосте (vLLM на Mac, llama-server, LM Studio): http://host.docker.internal:8080
    #   - vLLM в compose (docker compose --profile gpu up):            http://vllm:8080
    #   - api запущен без докера:                                       http://localhost:8080
    #   - внешний OpenAI-совместимый API:                               https://<host>  (+ LLM_API_KEY)
    LLM_RAW: str = "http://host.docker.internal:8080"
    LLM_API_KEY: str = "EMPTY"  # для vLLM с --api-key и внешних API

    # FastAPI configuration
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = os.getenv("PORT", 8000)

    @property
    def llm_headers(self) -> dict:
        return {"Authorization": f"Bearer {self.LLM_API_KEY}"}

    class Config:
        env_file = ".env"


settings = Settings()
