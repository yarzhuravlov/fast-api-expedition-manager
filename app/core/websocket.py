import asyncio
import json
from collections.abc import Iterable
from typing import Any

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: dict[int, WebSocket] = {}

    def connect(self, websocket: WebSocket, user_id: int):
        self._connections[user_id] = websocket

    def disconnect(self, user_id: int):
        self._connections.pop(user_id, None)

    async def _send_to_user(self, websocket: WebSocket, text: str):
        await websocket.send_text(text)

    async def send_to_user(
        self, user_id: int, event: str, data: dict[str, Any]
    ):
        websocket = self._connections.get(user_id)
        if websocket:
            try:
                await self._send_to_user(
                    websocket,
                    json.dumps(
                        {
                            "event": event,
                            "data": data,
                        },
                    ),
                )
            except Exception: # noqa: BLE001
                self.disconnect(user_id)

    async def broadcast_to_users(
        self, user_ids: Iterable[int], event: str, data: dict[str, Any]
    ):
        text: str = json.dumps(
            {
                "event": event,
                "data": data,
            },
        )

        targets = {
            user_id: ws
            for user_id in user_ids
            if (ws := self._connections.get(user_id))
        }

        results = await asyncio.gather(
            *[self._send_to_user(ws, text) for ws in targets.values()],
            return_exceptions=True,
            # in case if websocket disconnects during sending
        )

        # clean up dead connections
        for user_id, result in zip(targets.keys(), results):
            if isinstance(result, Exception):
                self.disconnect(user_id)


manager = ConnectionManager()
