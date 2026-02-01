from openai import OpenAI
from core.config import settings

client = OpenAI(base_url=f"{settings.LLM_RAW}/v1", api_key="EMPTY")
