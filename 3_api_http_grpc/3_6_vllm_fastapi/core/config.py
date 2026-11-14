import logging

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Настройки шлюза.

    Любое поле переопределяется переменной окружения с тем же именем или файлом .env, например:
        LLM_RAW=http://localhost:8080 MODEL_NAME=qwen3.5-9b python main.py
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    DEV_MODE: bool = True
    AUTH_TOKEN: str = "qwe"  # Bearer-токен, который шлюз ждёт от СВОИХ клиентов
    LOGGING: int | str = logging.INFO

    SYSTEM_PROMPT: str = "You're helpful AI assistant"

    # LLM config
    # пусто -> при старте шлюз спросит GET {LLM_RAW}/v1/models и возьмёт первую модель
    MODEL_NAME: str = ""
    MAX_TOKENS: int = 1024
    TEMPERATURE: float = 0.7

    # LLM server: любой OpenAI-совместимый (vLLM, vllm-metal, SGLang, llama.cpp, Ollama ...)
    LLM_RAW: str = "http://localhost:8080"
    # если шлюз в docker-контейнере, а LLM на хосте: LLM_RAW=http://host.docker.internal:8080
    # если оба в docker compose: LLM_RAW=http://vllm:8080
    LLM_API_KEY: str = "qwe"  # ключ LLM-сервера (vllm serve --api-key qwe); без --api-key подойдёт любой
    LLM_TIMEOUT: float = 300.0  # секунд на один запрос к LLM

    # FastAPI configuration
    HOST: str = "0.0.0.0"
    PORT: int = 8000


settings = Settings()
