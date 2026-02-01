from core.config import settings
from pydantic import BaseModel, root_validator


class GenerationRequest(BaseModel):
    conversation_id: str | None = None
    model: str
    prompt: str | None = None
    message: str | None = None
    enable_thinking: bool | None = True
    max_tokens: int | None = None
    temperature: float | None = None
    use_beam_search: bool | None = None
    top_k: int | None = None
    repetition_penalty: float | None = None

    @root_validator(pre=True)
    def apply_default_model(cls, values):
        if values.get("model") is None:
            values["model"] = settings.MODEL_NAME
        return values

    @root_validator(pre=True)
    def apply_default_temperature(cls, values):
        if values.get("temperature") is None:
            values["temperature"] = settings.TEMPERATURE
        return values

    @root_validator(pre=True)
    def apply_default_max_tokens(cls, values):
        if values.get("max_tokens") is None:
            values["max_tokens"] = settings.MAX_TOKENS
        return values
