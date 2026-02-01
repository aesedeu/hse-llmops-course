import json
from fastapi import Body, Depends, APIRouter, status
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse


from core.config import settings
from core.client import client
from src.input_classes import GenerationRequest
from src.auth import verify_token
from src.logger_config import logger

from core.db import *

generation_router = APIRouter(prefix="/api")


@generation_router.post(
    "/response",
    tags=["direct llm"],
    summary="Генерация ответа от LLM",
    dependencies=[Depends(verify_token)],
)
async def full_response(
    body: GenerationRequest = Body(...),
    session: AsyncSession = Depends(get_db),
):
    try:
        history = await get_last_messages(
            session,
            conversation_id=body.conversation_id
        )
        logger.info(history)
    except:
        # Если начало диалога
        history = None

    messages = build_messages(
        system_prompt=body.prompt or settings.SYSTEM_PROMPT,
        history=history,
        user_message=body.message,
    )

    model_params = {
        "model": body.model,
        "messages": messages,
        "extra_body": {
            "chat_template_kwargs": {"enable_thinking": body.enable_thinking}
        },
        "max_tokens": body.max_tokens,
    }
    if body.temperature is not None:
        model_params["temperature"] = body.temperature

    response = client.chat.completions.create(**model_params)

    # Если нет ризонинга, то нужно брать только `reasoning_content` - там весь ответ
    if body.enable_thinking:
        assistant_content = response.choices[0].message.content
    else:
        assistant_content = response.choices[0].message.reasoning_content

    # Сохраняем сообщение пользователя
    await save_message(
        session,
        conversation_id=body.conversation_id,
        role="user",
        content=body.message,
    )

    # Сохраняем сообщение от модели
    await save_message(
        session,
        conversation_id=body.conversation_id,
        role="assistant",
        content=assistant_content,
    )

    # if response.choices[0].message.content:
    #     logger.info(
    #         "\n**REASONING CONTENT:**"
    #         + response.choices[0].message.reasoning_content
    #         + "\n**CONTENT:**"
    #         + response.choices[0].message.content
    #         + "\n==================================="
    #         # extra={"message_type": "model_response"}, # for ELK
    #     )
    # else:
    #     logger.info(
    #         "\n**REASONING CONTENT:**"
    #         + response.choices[0].message.reasoning_content
    #         # extra={"message_type": "model_response"}, # for ELK
    #     )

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
        "extra_body": {
            "chat_template_kwargs": {"enable_thinking": body.enable_thinking}
        },
        "max_tokens": body.max_tokens,
        "stream": True,
    }

    if body.temperature is not None:
        model_params["temperature"] = body.temperature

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
