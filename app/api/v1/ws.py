import asyncio
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    WebSocket,
    WebSocketDisconnect,
    status,
)

from app.core.websocket import manager
from app.services.auth_service import AuthService


router = APIRouter(prefix="/ws", tags=["ws"])


@router.websocket("/")
async def websocket_endpoint(
    websocket: WebSocket,
    auth_service: Annotated[AuthService, Depends()],
):
    await websocket.accept()

    try:
        data = await asyncio.wait_for(websocket.receive_json(), timeout=10)
        token = data.get("token")

        if not token:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        user = await auth_service.get_current_user(token)
    except (asyncio.TimeoutError, HTTPException):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    manager.connect(websocket, user.id)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        manager.disconnect(user.id)
