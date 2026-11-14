import httpx
from openai import AsyncOpenAI

from core.config import settings

# Асинхронный клиент: внутри async-эндпоинтов FastAPI нельзя вызывать синхронный OpenAI() —
# он заблокирует event loop на всё время генерации, и остальные запросы (даже /healthcheck) будут ждать.
client = AsyncOpenAI(
    base_url=f"{settings.LLM_RAW}/v1",
    api_key=settings.LLM_API_KEY,
    timeout=httpx.Timeout(300, connect=5),  # долгий read для длинных ответов, быстрый отказ при недоступном сервере
    max_retries=2,
)
