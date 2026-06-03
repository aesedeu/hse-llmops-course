from core.config import settings
from pydantic import BaseModel, Field


class GenerationRequest(BaseModel):
    model: str = Field(default=settings.MODEL_NAME)
    prompt: str | None = None
    message: str
    max_tokens: int | None = Field(default=settings.MAX_TOKENS)
    temperature: float | None = Field(default=settings.TEMPERATURE)
    enable_thinking: bool | None = None
    use_beam_search: bool | None = None
    top_k: int | None = None
    repetition_penalty: float | None = None
