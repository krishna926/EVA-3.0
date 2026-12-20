from sqlalchemy import String, Text, ForeignKey, Boolean, Float
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base


class User(Base):
    __tablename__ = "eva_users"

    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(255))

    # Account-scoped preferences. Defaults mirror EVA 2.0.
    theme: Mapped[str] = mapped_column(String(10), default="dark")
    accent: Mapped[str] = mapped_column(String(7), default="#39d5ff")
    preferred_language: Mapped[str] = mapped_column(String(16), default="en")
    ai_response_style: Mapped[str] = mapped_column(String(16), default="detailed")
    elevenlabs_voice_id: Mapped[str] = mapped_column(String(128), default="")
    speaking_speed: Mapped[float] = mapped_column(Float, default=1.0)
    auto_speak_responses: Mapped[bool] = mapped_column(Boolean, default=False)
    high_contrast: Mapped[bool] = mapped_column(Boolean, default=False)
    reduce_motion: Mapped[bool] = mapped_column(Boolean, default=False)
    font_scale: Mapped[float] = mapped_column(Float, default=1.0)
    consent_save_conversations: Mapped[bool] = mapped_column(Boolean, default=True)
    consent_save_transcripts: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_save_documents: Mapped[bool] = mapped_column(Boolean, default=False)


class Chat(Base):
    __tablename__ = "eva_chats"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("eva_users.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(160))


class Message(Base):
    __tablename__ = "eva_messages"
    id: Mapped[int] = mapped_column(primary_key=True)
    chat_id: Mapped[int] = mapped_column(ForeignKey("eva_chats.id", ondelete="CASCADE"), index=True)
    role: Mapped[str] = mapped_column(String(20))
    content: Mapped[str] = mapped_column(Text)
