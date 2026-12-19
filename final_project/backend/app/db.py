from pydantic_settings import BaseSettings
from sqlalchemy import URL, text
from sqlalchemy.ext.asyncio import create_async_engine


class Settings(BaseSettings):
    postgres_chat_password: str
    litellm_api_key: str = ""
    litellm_model: str = ""
    litellm_base_url: str = "http://litellm:4000/v1"
    qdrant_url: str = "http://qdrant:6333"
    embedding_url: str = "http://embeddings:8000"
    qdrant_collection: str = "chat_documents"


cfg = Settings()
engine = create_async_engine(
    URL.create(
        "postgresql+asyncpg",
        username="chat",
        password=cfg.postgres_chat_password,
        host="postgres-chat",
        database="chat",
    ),
    pool_pre_ping=True,
)


async def query(sql, **params):
    async with engine.begin() as conn:
        result = await conn.execute(text(sql), params)
        if result.returns_rows:
            return [dict(row) for row in result.mappings()]
