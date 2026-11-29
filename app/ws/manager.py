from collections import defaultdict

from fastapi import WebSocket


class ConnectionManager:
    """Tracks active WebSocket connections per user ID."""

    def __init__(self) -> None:
        self.active_connections: dict[int, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: int, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections[user_id].append(websocket)

    def disconnect(self, user_id: int, websocket: WebSocket) -> bool:
        """Remove a socket; return True if the user now has no active connections."""
        sockets = self.active_connections.get(user_id, [])
        if websocket in sockets:
            sockets.remove(websocket)
        if not sockets:
            self.active_connections.pop(user_id, None)
            return True
        return False

    async def send_to_user(self, user_id: int, payload: dict) -> None:
        """Send a JSON event to all active sockets of a single user."""
        for ws in list(self.active_connections.get(user_id, [])):
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(user_id, ws)

    async def broadcast_to_users(self, user_ids: list[int], payload: dict) -> None:
        """Broadcast a JSON event to multiple users."""
        for uid in user_ids:
            await self.send_to_user(uid, payload)


manager = ConnectionManager()
