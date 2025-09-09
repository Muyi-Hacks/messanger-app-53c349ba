import json
import uuid
from typing import Dict, List, Set
from datetime import datetime

from fastapi import WebSocket, WebSocketDisconnect
from sqlmodel import Session

from app import crud
from app.core.db import get_db
from app.models import User, OnlineStatus, TypingStatus


class ConnectionManager:
    def __init__(self):
        # user_id -> list of websocket connections (multiple tabs/devices)
        self.active_connections: Dict[str, List[WebSocket]] = {}
        # chat_id -> set of user_ids
        self.chat_participants: Dict[str, Set[str]] = {}
        # user_id -> set of chat_ids they're typing in
        self.typing_users: Dict[str, Set[str]] = {}

    async def connect(self, websocket: WebSocket, user_id: str):
        await websocket.accept()
        if user_id not in self.active_connections:
            self.active_connections[user_id] = []
        self.active_connections[user_id].append(websocket)
        
        # Update user online status in database
        session = next(get_db())
        try:
            crud.update_user_online_status(session=session, user_id=uuid.UUID(user_id), is_online=True)
        finally:
            session.close()
        
        # Notify other users that this user is online
        await self.broadcast_online_status(user_id, True)

    async def disconnect(self, websocket: WebSocket, user_id: str):
        if user_id in self.active_connections:
            self.active_connections[user_id].remove(websocket)
            if not self.active_connections[user_id]:
                del self.active_connections[user_id]
                
                # Update user offline status in database
                session = next(get_db())
                try:
                    crud.update_user_online_status(session=session, user_id=uuid.UUID(user_id), is_online=False)
                finally:
                    session.close()
                
                # Notify other users that this user is offline
                await self.broadcast_online_status(user_id, False)
        
        # Clean up typing status
        if user_id in self.typing_users:
            for chat_id in self.typing_users[user_id].copy():
                await self.stop_typing(user_id, chat_id)

    async def send_personal_message(self, message: str, user_id: str):
        if user_id in self.active_connections:
            for connection in self.active_connections[user_id]:
                try:
                    await connection.send_text(message)
                except:
                    # Connection is broken, remove it
                    self.active_connections[user_id].remove(connection)

    async def send_message_to_chat(self, message: dict, chat_id: str):
        """Send message to all participants in a chat."""
        if chat_id in self.chat_participants:
            for user_id in self.chat_participants[chat_id]:
                await self.send_personal_message(json.dumps(message), user_id)

    async def add_user_to_chat(self, user_id: str, chat_id: str):
        """Add user to chat participant tracking."""
        if chat_id not in self.chat_participants:
            self.chat_participants[chat_id] = set()
        self.chat_participants[chat_id].add(user_id)

    async def remove_user_from_chat(self, user_id: str, chat_id: str):
        """Remove user from chat participant tracking."""
        if chat_id in self.chat_participants:
            self.chat_participants[chat_id].discard(user_id)
            if not self.chat_participants[chat_id]:
                del self.chat_participants[chat_id]

    async def start_typing(self, user_id: str, chat_id: str):
        """Handle user starting to type."""
        if user_id not in self.typing_users:
            self.typing_users[user_id] = set()
        self.typing_users[user_id].add(chat_id)
        
        # Notify other participants in the chat
        typing_message = {
            "type": "typing",
            "user_id": user_id,
            "chat_id": chat_id,
            "is_typing": True
        }
        await self.send_message_to_chat(typing_message, chat_id)

    async def stop_typing(self, user_id: str, chat_id: str):
        """Handle user stopping typing."""
        if user_id in self.typing_users:
            self.typing_users[user_id].discard(chat_id)
            if not self.typing_users[user_id]:
                del self.typing_users[user_id]
        
        # Notify other participants in the chat
        typing_message = {
            "type": "typing",
            "user_id": user_id,
            "chat_id": chat_id,
            "is_typing": False
        }
        await self.send_message_to_chat(typing_message, chat_id)

    async def broadcast_online_status(self, user_id: str, is_online: bool):
        """Broadcast user's online status to relevant users."""
        online_message = {
            "type": "online_status",
            "user_id": user_id,
            "is_online": is_online,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        # Send to all connected users (in real app, you'd optimize this)
        for connected_user_id in self.active_connections.keys():
            if connected_user_id != user_id:
                await self.send_personal_message(json.dumps(online_message), connected_user_id)

    async def handle_message(self, websocket: WebSocket, user_id: str, data: dict):
        """Handle incoming WebSocket messages."""
        message_type = data.get("type")
        
        if message_type == "join_chat":
            chat_id = data.get("chat_id")
            await self.add_user_to_chat(user_id, chat_id)
            
        elif message_type == "leave_chat":
            chat_id = data.get("chat_id")
            await self.remove_user_from_chat(user_id, chat_id)
            
        elif message_type == "start_typing":
            chat_id = data.get("chat_id")
            await self.start_typing(user_id, chat_id)
            
        elif message_type == "stop_typing":
            chat_id = data.get("chat_id")
            await self.stop_typing(user_id, chat_id)
            
        elif message_type == "new_message":
            # Message was created via API, broadcast to chat participants
            chat_id = data.get("chat_id")
            await self.send_message_to_chat({
                "type": "new_message",
                "message": data.get("message")
            }, chat_id)


# Global connection manager instance
manager = ConnectionManager()