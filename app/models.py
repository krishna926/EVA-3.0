from sqlalchemy import String,Text,ForeignKey
from sqlalchemy.orm import Mapped,mapped_column
from .db import Base
class User(Base):
 __tablename__="eva_users"
 id:Mapped[int]=mapped_column(primary_key=True)
 email:Mapped[str]=mapped_column(String(320),unique=True,index=True)
 name:Mapped[str]=mapped_column(String(100))
 password_hash:Mapped[str]=mapped_column(String(255))
 theme:Mapped[str]=mapped_column(String(10),default="dark")
 accent:Mapped[str]=mapped_column(String(7),default="#39d5ff")
class Chat(Base):
 __tablename__="eva_chats"
 id:Mapped[int]=mapped_column(primary_key=True)
 user_id:Mapped[int]=mapped_column(ForeignKey("eva_users.id",ondelete="CASCADE"),index=True)
 title:Mapped[str]=mapped_column(String(160))
class Message(Base):
 __tablename__="eva_messages"
 id:Mapped[int]=mapped_column(primary_key=True)
 chat_id:Mapped[int]=mapped_column(ForeignKey("eva_chats.id",ondelete="CASCADE"),index=True)
 role:Mapped[str]=mapped_column(String(20))
 content:Mapped[str]=mapped_column(Text)
