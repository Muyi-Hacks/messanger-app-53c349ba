import uuid
from datetime import datetime
from enum import Enum

from pydantic import EmailStr
from sqlmodel import Field, Relationship, SQLModel


# Shared properties
class UserBase(SQLModel):
    email: EmailStr = Field(unique=True, index=True, max_length=255)
    is_active: bool = True
    is_superuser: bool = False
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on creation
class UserCreate(UserBase):
    password: str = Field(min_length=8, max_length=40)


class UserRegister(SQLModel):
    email: EmailStr = Field(max_length=255)
    password: str = Field(min_length=8, max_length=40)
    full_name: str | None = Field(default=None, max_length=255)


# Properties to receive via API on update, all are optional
class UserUpdate(UserBase):
    email: EmailStr | None = Field(default=None, max_length=255)  # type: ignore
    password: str | None = Field(default=None, min_length=8, max_length=40)


class UserUpdateMe(SQLModel):
    full_name: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = Field(default=None, max_length=255)


class UpdatePassword(SQLModel):
    current_password: str = Field(min_length=8, max_length=40)
    new_password: str = Field(min_length=8, max_length=40)


# Database model, database table inferred from class name
class User(UserBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    hashed_password: str
    is_online: bool = Field(default=False)
    last_seen: datetime | None = Field(default=None)
    items: list["Item"] = Relationship(back_populates="owner", cascade_delete=True)


# Properties to return via API, id is always required
class UserPublic(UserBase):
    id: uuid.UUID


class UsersPublic(SQLModel):
    data: list[UserPublic]
    count: int


# Shared properties
class ItemBase(SQLModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=255)


# Properties to receive on item creation
class ItemCreate(ItemBase):
    pass


# Properties to receive on item update
class ItemUpdate(ItemBase):
    title: str | None = Field(default=None, min_length=1, max_length=255)  # type: ignore


# Database model, database table inferred from class name
class Item(ItemBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    owner_id: uuid.UUID = Field(
        foreign_key="user.id", nullable=False, ondelete="CASCADE"
    )
    owner: User | None = Relationship(back_populates="items")


# Properties to return via API, id is always required
class ItemPublic(ItemBase):
    id: uuid.UUID
    owner_id: uuid.UUID


class ItemsPublic(SQLModel):
    data: list[ItemPublic]
    count: int


# Generic message
class Message(SQLModel):
    message: str


# JSON payload containing access token
class Token(SQLModel):
    access_token: str
    token_type: str = "bearer"


# Contents of JWT token
class TokenPayload(SQLModel):
    sub: str | None = None


class NewPassword(SQLModel):
    token: str
    new_password: str = Field(min_length=8, max_length=40)


# Messaging models
class MessageType(str, Enum):
    TEXT = "text"
    IMAGE = "image"
    FILE = "file"


class ChatBase(SQLModel):
    name: str | None = Field(default=None, max_length=255)
    is_group: bool = False
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)


class ChatCreate(SQLModel):
    name: str | None = Field(default=None, max_length=255)
    is_group: bool = False
    participant_ids: list[uuid.UUID] = []


class Chat(ChatBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    messages: list["Message"] = Relationship(back_populates="chat", cascade_delete=True)
    participants: list["ChatParticipant"] = Relationship(back_populates="chat", cascade_delete=True)


class ChatParticipant(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chat_id: uuid.UUID = Field(foreign_key="chat.id", nullable=False, ondelete="CASCADE")
    user_id: uuid.UUID = Field(foreign_key="user.id", nullable=False, ondelete="CASCADE")
    joined_at: datetime = Field(default_factory=datetime.utcnow)
    last_read_at: datetime | None = Field(default=None)
    
    chat: Chat | None = Relationship(back_populates="participants")
    user: User | None = Relationship()


class MessageBase(SQLModel):
    content: str = Field(max_length=4000)
    message_type: MessageType = MessageType.TEXT
    created_at: datetime = Field(default_factory=datetime.utcnow)
    edited_at: datetime | None = Field(default=None)


class MessageCreate(SQLModel):
    content: str = Field(max_length=4000)
    message_type: MessageType = MessageType.TEXT
    chat_id: uuid.UUID


class MessageUpdate(SQLModel):
    content: str = Field(max_length=4000)


class Message(MessageBase, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    chat_id: uuid.UUID = Field(foreign_key="chat.id", nullable=False, ondelete="CASCADE")
    sender_id: uuid.UUID = Field(foreign_key="user.id", nullable=False, ondelete="CASCADE")
    
    chat: Chat | None = Relationship(back_populates="messages")
    sender: User | None = Relationship()


class MessagePublic(MessageBase):
    id: uuid.UUID
    chat_id: uuid.UUID
    sender_id: uuid.UUID
    sender: UserPublic | None = None


class MessagesPublic(SQLModel):
    data: list[MessagePublic]
    count: int


class ChatPublic(ChatBase):
    id: uuid.UUID
    participant_count: int = 0
    last_message: MessagePublic | None = None
    participants: list[UserPublic] = []


class ChatsPublic(SQLModel):
    data: list[ChatPublic]
    count: int


class OnlineStatus(SQLModel):
    user_id: uuid.UUID
    is_online: bool
    last_seen: datetime | None = None


class TypingStatus(SQLModel):
    user_id: uuid.UUID
    chat_id: uuid.UUID
    is_typing: bool
