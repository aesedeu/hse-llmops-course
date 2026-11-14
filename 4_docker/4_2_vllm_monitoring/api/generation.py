import json
from fastapi import Body, Depends, APIRouter, status
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse


from core.config import settings
from core.client import client
from src.input_classes import GenerationRequest
from src.auth import verify_token
from src.logger_config import logger

generation_router = APIRouter(prefix="/api")


def get_reasoning(obj) -> str | None:
    """Рассуждения модели: в свежих vLLM поле называется `reasoning`,
    в старых (и в части других серверов) — `reasoning_content`."""
    return getattr(obj, "reasoning", None) or getattr(obj, "reasoning_content", None)


@generation_router.post(
    "/response",
    tags=["direct llm"],
    summary="Генерация ответа от LLM",
    dependencies=[Depends(verify_token)],
)
async def full_response(body: GenerationRequest = Body(...)):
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

    response = await client.chat.completions.create(**model_params)

    message = response.choices[0].message
    reasoning = get_reasoning(message) or ""
    if message.content:
        logger.info(
            "\n**REASONING CONTENT:**"
            + reasoning
            + "\n**CONTENT:**"
            + message.content
            + "\n==================================="
            # extra={"message_type": "model_response"}, # for ELK
        )
    else:
        logger.info(
            "\n**REASONING CONTENT:**"
            + reasoning
            # extra={"message_type": "model_response"}, # for ELK
        )

    return JSONResponse(content=response.to_dict())


@generation_router.post(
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

    if not user_message:
        raise ValueError("Empty user message")

    messages.append({"role": "user", "content": user_message})

    model_params = {
        "model": body.model,
        "messages": messages,
        "max_tokens": body.max_tokens,
        "stream": True,
    }

    if body.temperature is not None:
        model_params["temperature"] = body.temperature

    async def event_generator():
        stream = None
        try:
            stream = await client.chat.completions.create(**model_params)

            async for chunk in stream:
                if not chunk.choices:  # служебные чанки (например, usage) без choices
                    continue
                delta = chunk.choices[0].delta

                payload = {
                    "content": getattr(delta, "content", None),
                    "reasoning_content": get_reasoning(delta),
                    "finish_reason": chunk.choices[0].finish_reason,
                }

                # SSE format
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"
            yield "data: [DONE]\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        finally:
            # клиент отключился или поток закончился: закрываем соединение с vLLM,
            # чтобы сервер прервал генерацию и освободил KV-cache
            if stream is not None:
                await stream.close()

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )
