from sqlalchemy import select
from core.db.models import Message, Conversation
import uuid


async def get_last_messages(session, conversation_id: str, limit: int = 5):
    """
    Получает последние `limit` пар сообщений (user + assistant) для conversation_id.
    Если conversation не существует или сообщений нет — возвращает пустой список.
    """
    # Проверяем, существует ли conversation
    conv_exists = await session.execute(
        select(Conversation.id).where(Conversation.id == conversation_id)
    )
    if conv_exists.scalar() is None:
        return []

    # Достаём последние `limit` записей Message (каждая уже содержит user+assistant)
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = result.scalars().all()

    # Возвращаем в хронологическом порядке (старые → новые)
    return list(reversed(messages))


async def save_message(
    session,
    conversation_id: str,
    user_content: str,
    reasoning_content: str,
    assistant_content: str,
    user_id: str = None,
):
    """
    Сохраняет сообщение (user/assistant) в БД.
    Если conversation_id не существует — создаёт новую запись в conversations.
    """
    # Проверяем, существует ли conversation
    conv = await session.get(Conversation, conversation_id)
    if not conv:
        # Если user_id не передан, можно поставить None или 'unknown'
        conv = Conversation(id=conversation_id, user_id=user_id or "unknown")
        session.add(conv)
        await session.commit()  # сохраняем conversation перед messages

    # Сохраняем сообщение
    msg = Message(
        id=str(uuid.uuid4()),  # уникальный ID для сообщения
        conversation_id=conversation_id,
        user_content=user_content,
        reasoning_content=reasoning_content,
        assistant_content=assistant_content,
    )
    session.add(msg)
    await session.commit()
    return msg
