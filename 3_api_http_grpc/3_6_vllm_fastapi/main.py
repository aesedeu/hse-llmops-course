import asyncio
import json
from contextlib import asynccontextmanager

import anyio
import httpx
import openai
import uvicorn
from openai import AsyncOpenAI

from core.config import settings
from src.auth import verify_token
from src.logger_config import logger
from src.input_classes import GenerationRequest

from fastapi import Body, Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse


# Асинхронный клиент: пока модель генерирует, event loop обслуживает другие запросы.
# (синхронный OpenAI() внутри async def заблокировал бы весь сервер на время генерации)
llm = AsyncOpenAI(
    base_url=f"{settings.LLM_RAW}/v1",
    api_key=settings.LLM_API_KEY,
    timeout=settings.LLM_TIMEOUT,
    max_retries=2,  # SDK сам ретраит 408/409/429/5xx и сетевые ошибки с backoff
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup: проверяем LLM-сервер и выбираем модель. Shutdown: закрываем соединения."""
    if not settings.MODEL_NAME:
        try:
            models = await llm.models.list()
            settings.MODEL_NAME = models.data[0].id
        except Exception as e:
            logger.warning(f"LLM server {settings.LLM_RAW} is not available yet: {e}")
    logger.info(f"LLM server: {settings.LLM_RAW} | model: {settings.MODEL_NAME or '?'}")
    yield
    await llm.close()


app = FastAPI(
    root_path="/api",
    title="demo",
    version="0.2",
    description="FastAPI gateway over OpenAI-compatible LLM server (authorization required)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    # allow_origins=["http://localhost"],  # или ["*"] для разрешения всех
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _message_part(message, field: str) -> str | None:
    """Read optional OpenAI-compatible message fields without assuming SDK attrs exist."""
    value = getattr(message, field, None)
    if value is not None:
        return value

    if hasattr(message, "model_extra") and message.model_extra:
        return message.model_extra.get(field)

    return None


def _reasoning(message) -> str | None:
    # vLLM отдаёт рассуждения в поле `reasoning` (старое имя — `reasoning_content`)
    return _message_part(message, "reasoning") or _message_part(message, "reasoning_content")


def _build_params(body: GenerationRequest, stream: bool) -> dict:
    """Собираем запрос к /v1/chat/completions из запроса к шлюзу."""
    messages = [
        {"role": "system", "content": body.prompt or settings.SYSTEM_PROMPT},
        {"role": "user", "content": body.message},
    ]
    params = {
        "model": body.model or settings.MODEL_NAME,
        "messages": messages,
        "max_tokens": body.max_tokens,
        "stream": stream,
    }
    if body.temperature is not None:
        params["temperature"] = body.temperature

    # параметры, которых нет в OpenAI API, передаём через extra_body
    extra_body = {}
    if body.enable_thinking is not None:
        extra_body["chat_template_kwargs"] = {"enable_thinking": body.enable_thinking}
    if body.top_k is not None:
        extra_body["top_k"] = body.top_k
    if body.repetition_penalty is not None:
        extra_body["repetition_penalty"] = body.repetition_penalty
    if extra_body:
        params["extra_body"] = extra_body
    return params


@app.post(
    "/response",
    tags=["direct llm"],
    summary="Генерация ответа от LLM",
    dependencies=[Depends(verify_token)],
)
async def full_response(body: GenerationRequest = Body(...)):
    try:
        response = await llm.chat.completions.create(**_build_params(body, stream=False))
    except openai.APITimeoutError:
        raise HTTPException(status_code=504, detail="LLM server timeout")
    except openai.APIConnectionError:
        raise HTTPException(status_code=502, detail=f"LLM server {settings.LLM_RAW} is unavailable")
    except openai.APIStatusError as e:
        # пробрасываем код LLM-сервера (400 — слишком длинный промпт, 404 — нет модели, 429 ...)
        raise HTTPException(status_code=e.status_code, detail=e.message)

    message = response.choices[0].message
    content = _message_part(message, "content")
    reasoning = _reasoning(message)

    if content:
        logger.info(
            "\n**REASONING CONTENT:**"
            + (reasoning or "")
            + "\n**CONTENT:**"
            + content
            + "\n==================================="
            # extra={"message_type": "model_response"}, # for ELK
        )
    elif reasoning:
        logger.info("\n**REASONING CONTENT:**" + reasoning)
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
    params = _build_params(body, stream=True)

    async def event_generator():
        stream = None
        try:
            stream = await llm.chat.completions.create(**params)

            async for chunk in stream:
                if not chunk.choices:  # например, финальный чанк с usage
                    continue
                choice = chunk.choices[0]
                payload = {
                    "content": choice.delta.content,
                    "reasoning_content": _reasoning(choice.delta),
                    "finish_reason": choice.finish_reason,
                }
                # SSE format: "data: <json>\n\n"
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

            yield "data: [DONE]\n\n"

        except (asyncio.CancelledError, GeneratorExit):
            # клиент закрыл соединение -> Starlette отменяет генератор
            logger.warning("client disconnected -> cancel generation")
            raise
        except Exception as e:
            logger.exception("stream error")
            yield f"data: {json.dumps({'error': str(e)}, ensure_ascii=False)}\n\n"
        finally:
            if stream is not None:
                # закрываем HTTP-соединение с LLM-сервером -> vLLM делает abort запроса
                # и освобождает слот батча и KV-cache. shield: задача уже отменена,
                # без него await внутри finally тоже был бы прерван.
                with anyio.CancelScope(shield=True):
                    await stream.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},  # не буферизовать в nginx
    )


@app.get(
    "/metrics",
    tags=["tech"],
    summary="Метрики работы LLM",
)
async def metrics():
    logger.info("/metrics")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(f"{settings.LLM_RAW}/metrics")
        response.raise_for_status()

    return PlainTextResponse(content=response.text)


@app.get(
    "/models",
    tags=["tech"],
    summary="Доступный LLM",
)
async def models():
    logger.info("/models")
    async with httpx.AsyncClient(timeout=10) as client:
        response = await client.get(
            f"{settings.LLM_RAW}/v1/models",
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
        )
        response.raise_for_status()

    return PlainTextResponse(content=response.text, media_type="application/json")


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
