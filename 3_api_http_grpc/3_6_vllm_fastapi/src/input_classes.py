from core.config import settings
from pydantic import BaseModel, Field


class GenerationRequest(BaseModel):
    # None -> settings.MODEL_NAME (задаётся через env или определяется по /v1/models)
    model: str | None = None
    prompt: str | None = None
    message: str = Field(min_length=1)
    max_tokens: int | None = Field(default=settings.MAX_TOKENS)
    temperature: float | None = Field(default=settings.TEMPERATURE)
    enable_thinking: bool | None = None
    # vLLM-специфичные sampling-параметры (уходят в extra_body)
    top_k: int | None = None
    repetition_penalty: float | None = None
