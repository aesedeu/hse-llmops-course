from contextlib import asynccontextmanager

import httpx
import uvicorn
from openai import OpenAI
import json

from core.config import settings
from src.auth import verify_token
from src.logger_config import logger
from src.input_classes import GenerationRequest

from fastapi import Body, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse


@asynccontextmanager
async def connections(app: FastAPI):
    """Initialize connections on startup"""
    logger.info(settings.LLM_RAW)
    yield
    """Close connections on shutdown"""


app = FastAPI(
    root_path="/api",
    title="demo",
    version="0.1",
    description="demo description (authorization required)",
    lifespan=connections,
)

app.add_middleware(
    CORSMiddleware,
    # allow_origins=["http://localhost"],  # или ["*"] для разрешения всех
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

client = OpenAI(base_url=f"{settings.LLM_RAW}/v1", api_key=settings.AUTH_TOKEN)


def _message_part(message, field: str) -> str | None:
    """Read optional OpenAI-compatible message fields without assuming SDK attrs exist."""
    value = getattr(message, field, None)
    if value is not None:
        return value

    if hasattr(message, "model_extra") and message.model_extra:
        return message.model_extra.get(field)

    return None


@app.post(
    "/response",
    tags=["direct llm"],
    summary="Генерация ответа от LLM",
    dependencies=[Depends(verify_token)],
)
async def full_response(
    body: GenerationRequest = Body(...)
):
    user_message = body.message
    custom_prompt = body.prompt

    messages = []
    if custom_prompt:
        messages.append({"role": "system", "content": custom_prompt})
    else:
        messages.append({"role": "system", "content": settings.SYSTEM_PROMPT})

    messages.append({"role": "user", "content": user_message})

    model_params = {
        "model": body.model,
        "messages": messages,
        "max_tokens": body.max_tokens,
    }
    if body.temperature is not None:
        model_params["temperature"] = body.temperature
    if body.enable_thinking is not None:
        model_params["extra_body"] = {
            "chat_template_kwargs": {
                "enable_thinking": body.enable_thinking
            }
        }

    response = client.chat.completions.create(**model_params)
    message = response.choices[0].message
    content = _message_part(message, "content")
    reasoning_content = _message_part(message, "reasoning_content")

    if content:
        logger.info(
            "\n**REASONING CONTENT:**"
            + (reasoning_content or "")
            + "\n**CONTENT:**"
            + content
            + "\n==================================="
            # extra={"message_type": "model_response"}, # for ELK
        )
    elif reasoning_content:
        logger.info(
            "\n**REASONING CONTENT:**"
            + reasoning_content
            # extra={"message_type": "model_response"}, # for ELK
        )
    else:
        logger.info("\n**EMPTY MODEL RESPONSE**")

    return JSONResponse(content=response.to_dict())


@app.post(
    "/stream",
    tags=["direct llm"],
    summary="Streaming генерация ответа от LLM",
    dependencies=[Depends(verify_token)],
)
async def stream_response(body: GenerationRequest = Body(...)):
    user_message = body.message
    custom_prompt = body.prompt

    messages = []

    if custom_prompt:
        messages.append({"role": "system", "content": custom_prompt})
    else:
        messages.append({"role": "system", "content": settings.SYSTEM_PROMPT})

    if not user_message.strip():
        raise HTTPException(status_code=400, detail="Empty user message")

    messages.append({"role": "user", "content": user_message})

    model_params = {
        "model": body.model,
        "messages": messages,
        "max_tokens": body.max_tokens,
        "stream": True,
    }

    if body.temperature is not None:
        model_params["temperature"] = body.temperature
    if body.enable_thinking is not None:
        model_params["extra_body"] = {
            "chat_template_kwargs": {
                "enable_thinking": body.enable_thinking
            }
        }

    def event_generator():
        try:
            stream = client.chat.completions.create(**model_params)

            for chunk in stream:
                delta = chunk.choices[0].delta

                payload = {
                    "content": getattr(delta, "content", None),
                    "reasoning_content": getattr(delta, "reasoning_content", None),
                    "finish_reason": chunk.choices[0].finish_reason,
                }

                # SSE format
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )


@app.get(
    "/metrics",
    tags=["tech"],
    summary="Метрики работы LLM",
)
async def models():
    logger.info("/metrics")
    async with httpx.AsyncClient(timeout=None) as client:
        response = await client.get(f"{settings.LLM_RAW}/metrics")
        response.raise_for_status()

    return PlainTextResponse(content=response.text)


@app.get(
    "/models",
    tags=["tech"],
    summary="Доступный LLM",
)
async def metrics():
    logger.info("/models")
    async with httpx.AsyncClient(timeout=None) as client:
        response = await client.get(f"{settings.LLM_RAW}/v1/models")
        response.raise_for_status()

    return PlainTextResponse(content=response.text)


@app.get(
    "/healthcheck",
    tags=["tech"],
    summary="Состояние доступности API",
)
async def healthcheck():
    logger.info("/healthcheck")
    return JSONResponse(content={"health": "ready"}, status_code=status.HTTP_200_OK)


if __name__ == "__main__":
    try:
        uvicorn.run(app="main:app", host=settings.HOST, port=settings.PORT, reload=True)
        logger.info("STARTUP COMPLETED!")
    except Exception:
        logger.exception("STARTUP FAILED!")
