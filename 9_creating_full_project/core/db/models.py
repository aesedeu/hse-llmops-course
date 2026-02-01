from sqlalchemy import Column, String, Text, DateTime, ForeignKey
from sqlalchemy.sql import func
from sqlalchemy.orm import declarative_base


Base = declarative_base()


class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True)  # conversation_id
    user_id = Column(String, nullable=False)
    created_at = Column(DateTime, server_default=func.now())


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True)  # message_id
    conversation_id = Column(
        String,
        ForeignKey("conversations.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_content = Column(Text, nullable=False)
    reasoning_content = Column(Text, nullable=False)
    assistant_content = Column(Text, nullable=False)
    created_at = Column(DateTime, server_default=func.now())
