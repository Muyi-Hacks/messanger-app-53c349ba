import json
import sentry_sdk
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, Depends
from fastapi.routing import APIRoute
from starlette.middleware.cors import CORSMiddleware

from app.api.main import api_router
from app.core.config import settings
from app.websocket import manager
from app.api.deps import get_current_user_from_token


def custom_generate_unique_id(route: APIRoute) -> str:
    return f"{route.tags[0]}-{route.name}"


if settings.SENTRY_DSN and settings.ENVIRONMENT != "local":
    sentry_sdk.init(dsn=str(settings.SENTRY_DSN), enable_tracing=True)

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    generate_unique_id_function=custom_generate_unique_id,
)

# Set all CORS enabled origins
if settings.all_cors_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.all_cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

app.include_router(api_router, prefix=settings.API_V1_STR)


@app.websocket("/ws/{token}")
async def websocket_endpoint(websocket: WebSocket, token: str):
    """WebSocket endpoint for real-time messaging."""
    try:
        # Authenticate user from token
        user = await get_current_user_from_token(token)
        user_id = str(user.id)
        
        await manager.connect(websocket, user_id)
        
        try:
            while True:
                data = await websocket.receive_text()
                message = json.loads(data)
                await manager.handle_message(websocket, user_id, message)
                
        except WebSocketDisconnect:
            await manager.disconnect(websocket, user_id)
            
    except Exception as e:
        # Authentication failed or other error
        await websocket.close(code=4001, reason="Authentication failed")
