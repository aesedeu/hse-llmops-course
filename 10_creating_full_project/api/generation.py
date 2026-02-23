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
            conversation_id=body.conversation_id,
            limit=settings.LIMIT_EXTRACTION_HISTORY
        )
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
        reasoning_content = response.choices[0].message.reasoning_content
    else:
        assistant_content = response.choices[0].message.reasoning_content
        reasoning_content = "disabled_reasoning"

    # Сохраняем сообщения
    await save_message(
        session,
        conversation_id=body.conversation_id,
        user_content=body.message,
        reasoning_content=reasoning_content,
        assistant_content=assistant_content,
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
async def stream_response(
    body: GenerationRequest = Body(...),
    session: AsyncSession = Depends(get_db),
):
    try:
        history = await get_last_messages(
            session,
            conversation_id=body.conversation_id,
            limit=settings.LIMIT_EXTRACTION_HISTORY,
        )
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
        "stream": True
    }
    if body.temperature is not None:
        model_params["temperature"] = body.temperature

    async def event_generator():
        assistant_content = ""
        if body.enable_thinking:
            reasoning_content = ""
        else:
            reasoning_content = "disabled_reasoning"

        try:
            stream = client.chat.completions.create(**model_params)

            for chunk in stream:
                delta = chunk.choices[0].delta

                # Сборка чанков для сохранения
                if body.enable_thinking:
                    content_part = getattr(delta, "content", "")
                    reasoning_part = getattr(delta, "reasoning_content", "")
                    assistant_content += content_part or ""
                    reasoning_content += reasoning_part or ""
                else:
                    reasoning_part = getattr(delta, "reasoning_content", "")
                    assistant_content += reasoning_part or ""

                payload = {
                    "content": getattr(delta, "content", None),
                    "reasoning_content": getattr(delta, "reasoning_content", None),
                    "finish_reason": chunk.choices[0].finish_reason,
                }

                # SSE
                yield f"data: {json.dumps(payload, ensure_ascii=False)}\n\n"

        except Exception as e:
            yield f"data: {json.dumps({'error': str(e)})}\n\n"
        finally:

            await save_message(
                session=session,
                conversation_id=body.conversation_id,
                user_content=body.message,
                assistant_content=assistant_content,
                reasoning_content=reasoning_content,
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
    )
