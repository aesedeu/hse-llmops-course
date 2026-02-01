from sqlalchemy import select
from core.db.models import Message, Conversation
import uuid


async def get_last_messages(session, conversation_id: str, limit: int = 10):
    """
    Получает последние N сообщений пользователя и ассистента для conversation_id.
    Если conversation не существует или сообщений нет — возвращает пустой список.
    """
    # проверяем, существует ли conversation
    conv_exists = await session.execute(
        select(Conversation.id).where(Conversation.id == conversation_id)
    )
    if conv_exists.scalar() is None:
        # conversation не найдено → пустой список
        return []

    # достаём последние сообщения
    result = await session.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id)
        .where(Message.role.in_(["user", "assistant"]))
        .order_by(Message.created_at.desc())
        .limit(limit)
    )
    messages = result.scalars().all()
    return list(reversed(messages))


async def save_message(
    session, conversation_id: str, role: str, content: str, user_id: str = None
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
        role=role,
        content=content,
    )
    session.add(msg)
    await session.commit()
    return msg
