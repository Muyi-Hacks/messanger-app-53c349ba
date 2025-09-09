import uuid
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app import crud
from app.api.deps import CurrentUser, get_db
from app.models import (
    ChatCreate, ChatPublic, ChatsPublic,
    MessageCreate, MessageUpdate, MessagePublic, MessagesPublic,
    UserPublic
)

router = APIRouter()


@router.post("/chats/", response_model=ChatPublic)
def create_chat(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    chat_in: ChatCreate
) -> Any:
    """Create a new chat."""
    chat = crud.create_chat(session=session, chat_in=chat_in, creator_id=current_user.id)
    
    # Get participants for response
    participants = crud.get_chat_participants(session=session, chat_id=chat.id)
    
    return ChatPublic(
        id=chat.id,
        name=chat.name,
        is_group=chat.is_group,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        participant_count=len(participants),
        participants=[UserPublic.model_validate(p) for p in participants]
    )


@router.get("/chats/", response_model=ChatsPublic)
def get_user_chats(
    session: Session = Depends(get_db),
    current_user: CurrentUser
) -> Any:
    """Get all chats for the current user."""
    chats = crud.get_user_chats(session=session, user_id=current_user.id)
    
    chat_publics = []
    for chat in chats:
        participants = crud.get_chat_participants(session=session, chat_id=chat.id)
        
        # Get last message
        messages = crud.get_chat_messages(session=session, chat_id=chat.id, limit=1)
        last_message = None
        if messages:
            msg = messages[0]
            last_message = MessagePublic(
                id=msg.id,
                content=msg.content,
                message_type=msg.message_type,
                created_at=msg.created_at,
                edited_at=msg.edited_at,
                chat_id=msg.chat_id,
                sender_id=msg.sender_id,
                sender=UserPublic.model_validate(msg.sender) if msg.sender else None
            )
        
        chat_publics.append(ChatPublic(
            id=chat.id,
            name=chat.name,
            is_group=chat.is_group,
            created_at=chat.created_at,
            updated_at=chat.updated_at,
            participant_count=len(participants),
            last_message=last_message,
            participants=[UserPublic.model_validate(p) for p in participants]
        ))
    
    return ChatsPublic(data=chat_publics, count=len(chat_publics))


@router.get("/chats/{chat_id}", response_model=ChatPublic)
def get_chat(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    chat_id: uuid.UUID
) -> Any:
    """Get a specific chat by ID."""
    chat = crud.get_chat_by_id(session=session, chat_id=chat_id, user_id=current_user.id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    participants = crud.get_chat_participants(session=session, chat_id=chat.id)
    
    return ChatPublic(
        id=chat.id,
        name=chat.name,
        is_group=chat.is_group,
        created_at=chat.created_at,
        updated_at=chat.updated_at,
        participant_count=len(participants),
        participants=[UserPublic.model_validate(p) for p in participants]
    )


@router.post("/chats/{chat_id}/messages/", response_model=MessagePublic)
def create_message(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    chat_id: uuid.UUID,
    message_in: MessageCreate
) -> Any:
    """Create a new message in a chat."""
    # Verify user is participant in chat
    chat = crud.get_chat_by_id(session=session, chat_id=chat_id, user_id=current_user.id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    # Ensure chat_id matches URL parameter
    message_in.chat_id = chat_id
    
    message = crud.create_message(session=session, message_in=message_in, sender_id=current_user.id)
    
    return MessagePublic(
        id=message.id,
        content=message.content,
        message_type=message.message_type,
        created_at=message.created_at,
        edited_at=message.edited_at,
        chat_id=message.chat_id,
        sender_id=message.sender_id,
        sender=UserPublic.model_validate(current_user)
    )


@router.get("/chats/{chat_id}/messages/", response_model=MessagesPublic)
def get_chat_messages(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    chat_id: uuid.UUID,
    skip: int = 0,
    limit: int = 50
) -> Any:
    """Get messages from a chat."""
    # Verify user is participant in chat
    chat = crud.get_chat_by_id(session=session, chat_id=chat_id, user_id=current_user.id)
    if not chat:
        raise HTTPException(status_code=404, detail="Chat not found")
    
    messages = crud.get_chat_messages(session=session, chat_id=chat_id, skip=skip, limit=limit)
    
    message_publics = []
    for message in messages:
        message_publics.append(MessagePublic(
            id=message.id,
            content=message.content,
            message_type=message.message_type,
            created_at=message.created_at,
            edited_at=message.edited_at,
            chat_id=message.chat_id,
            sender_id=message.sender_id,
            sender=UserPublic.model_validate(message.sender) if message.sender else None
        ))
    
    return MessagesPublic(data=list(reversed(message_publics)), count=len(message_publics))


@router.put("/messages/{message_id}", response_model=MessagePublic)
def update_message(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    message_id: uuid.UUID,
    message_in: MessageUpdate
) -> Any:
    """Update a message (only by sender)."""
    message = session.get(Message, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    
    if message.sender_id != current_user.id:
        raise HTTPException(status_code=403, detail="Can only edit your own messages")
    
    message = crud.update_message(session=session, message=message, message_in=message_in)
    
    return MessagePublic(
        id=message.id,
        content=message.content,
        message_type=message.message_type,
        created_at=message.created_at,
        edited_at=message.edited_at,
        chat_id=message.chat_id,
        sender_id=message.sender_id,
        sender=UserPublic.model_validate(current_user)
    )


@router.delete("/messages/{message_id}")
def delete_message(
    *,
    session: Session = Depends(get_db),
    current_user: CurrentUser,
    message_id: uuid.UUID
) -> Any:
    """Delete a message (only by sender)."""
    message = session.get(Message, message_id)
    if not message:
        raise HTTPException(status_code=404, detail="Message not found")
    
    if message.sender_id != current_user.id:
        raise HTTPException(status_code=403, detail="Can only delete your own messages")
    
    crud.delete_message(session=session, message=message)
    return {"message": "Message deleted successfully"}