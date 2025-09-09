import uuid
from typing import Any
from datetime import datetime

from sqlmodel import Session, select, and_

from app.core.security import get_password_hash, verify_password
from app.models import (
    Item, ItemCreate, User, UserCreate, UserUpdate,
    Chat, ChatCreate, ChatParticipant, Message, MessageCreate, MessageUpdate
)


def create_user(*, session: Session, user_create: UserCreate) -> User:
    db_obj = User.model_validate(
        user_create, update={"hashed_password": get_password_hash(user_create.password)}
    )
    session.add(db_obj)
    session.commit()
    session.refresh(db_obj)
    return db_obj


def update_user(*, session: Session, db_user: User, user_in: UserUpdate) -> Any:
    user_data = user_in.model_dump(exclude_unset=True)
    extra_data = {}
    if "password" in user_data:
        password = user_data["password"]
        hashed_password = get_password_hash(password)
        extra_data["hashed_password"] = hashed_password
    db_user.sqlmodel_update(user_data, update=extra_data)
    session.add(db_user)
    session.commit()
    session.refresh(db_user)
    return db_user


def get_user_by_email(*, session: Session, email: str) -> User | None:
    statement = select(User).where(User.email == email)
    session_user = session.exec(statement).first()
    return session_user


def authenticate(*, session: Session, email: str, password: str) -> User | None:
    db_user = get_user_by_email(session=session, email=email)
    if not db_user:
        return None
    if not verify_password(password, db_user.hashed_password):
        return None
    return db_user


def create_item(*, session: Session, item_in: ItemCreate, owner_id: uuid.UUID) -> Item:
    db_item = Item.model_validate(item_in, update={"owner_id": owner_id})
    session.add(db_item)
    session.commit()
    session.refresh(db_item)
    return db_item


# Messaging CRUD operations
def create_chat(*, session: Session, chat_in: ChatCreate, creator_id: uuid.UUID) -> Chat:
    db_chat = Chat.model_validate(chat_in)
    session.add(db_chat)
    session.commit()
    session.refresh(db_chat)
    
    # Add creator as participant
    creator_participant = ChatParticipant(
        chat_id=db_chat.id,
        user_id=creator_id
    )
    session.add(creator_participant)
    
    # Add other participants
    for participant_id in chat_in.participant_ids:
        if participant_id != creator_id:
            participant = ChatParticipant(
                chat_id=db_chat.id,
                user_id=participant_id
            )
            session.add(participant)
    
    session.commit()
    return db_chat


def get_user_chats(*, session: Session, user_id: uuid.UUID) -> list[Chat]:
    statement = (
        select(Chat)
        .join(ChatParticipant)
        .where(ChatParticipant.user_id == user_id)
        .order_by(Chat.updated_at.desc())
    )
    return list(session.exec(statement).all())


def get_chat_by_id(*, session: Session, chat_id: uuid.UUID, user_id: uuid.UUID) -> Chat | None:
    statement = (
        select(Chat)
        .join(ChatParticipant)
        .where(
            and_(
                Chat.id == chat_id,
                ChatParticipant.user_id == user_id
            )
        )
    )
    return session.exec(statement).first()


def create_message(*, session: Session, message_in: MessageCreate, sender_id: uuid.UUID) -> Message:
    db_message = Message.model_validate(message_in, update={"sender_id": sender_id})
    session.add(db_message)
    
    # Update chat's updated_at timestamp
    chat = session.get(Chat, message_in.chat_id)
    if chat:
        chat.updated_at = datetime.utcnow()
        session.add(chat)
    
    session.commit()
    session.refresh(db_message)
    return db_message


def get_chat_messages(*, session: Session, chat_id: uuid.UUID, skip: int = 0, limit: int = 50) -> list[Message]:
    statement = (
        select(Message)
        .where(Message.chat_id == chat_id)
        .order_by(Message.created_at.desc())
        .offset(skip)
        .limit(limit)
    )
    return list(session.exec(statement).all())


def update_message(*, session: Session, message: Message, message_in: MessageUpdate) -> Message:
    message_data = message_in.model_dump(exclude_unset=True)
    message_data["edited_at"] = datetime.utcnow()
    message.sqlmodel_update(message_data)
    session.add(message)
    session.commit()
    session.refresh(message)
    return message


def delete_message(*, session: Session, message: Message) -> None:
    session.delete(message)
    session.commit()


def get_chat_participants(*, session: Session, chat_id: uuid.UUID) -> list[User]:
    statement = (
        select(User)
        .join(ChatParticipant)
        .where(ChatParticipant.chat_id == chat_id)
    )
    return list(session.exec(statement).all())


def update_user_online_status(*, session: Session, user_id: uuid.UUID, is_online: bool) -> User | None:
    user = session.get(User, user_id)
    if user:
        user.is_online = is_online
        if not is_online:
            user.last_seen = datetime.utcnow()
        session.add(user)
        session.commit()
        session.refresh(user)
    return user
