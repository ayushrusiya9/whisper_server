from fastapi import APIRouter, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select

from app.core.security import decode_access_token
from app.db.session import AsyncSessionLocal
from app.models.conversation import ConversationMember
from app.models.message import Message
from app.models.user import User
from app.ws.manager import manager

router = APIRouter()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, token: str = Query(...)) -> None:
    """Real-time WebSocket endpoint for messaging, typing indicators, and presence."""
    user_id = decode_access_token(token)
    if user_id is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    async with AsyncSessionLocal() as db:
        user_res = await db.execute(select(User).where(User.id == user_id))
        user = user_res.scalar_one_or_none()
        if user is None:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        username = user.username
        user.is_online = True
        await db.commit()

    await manager.connect(user_id, websocket)

    try:
        while True:
            data = await websocket.receive_json()
            event_type = data.get("type")

            if event_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue

            conversation_id = data.get("conversation_id")
            if not isinstance(conversation_id, int):
                continue

            async with AsyncSessionLocal() as db:
                members_res = await db.execute(
                    select(ConversationMember.user_id).where(
                        ConversationMember.conversation_id == conversation_id
                    )
                )
                member_ids = list(members_res.scalars().all())

                if user_id not in member_ids:
                    await websocket.send_json({"type": "error", "detail": "Not a member"})
                    continue

                if event_type == "message":
                    content = (data.get("content") or "").strip()
                    if not content:
                        continue
                    msg = Message(
                        conversation_id=conversation_id,
                        sender_id=user_id,
                        content=content,
                        message_type=data.get("message_type", "text"),
                    )
                    db.add(msg)
                    await db.commit()
                    await db.refresh(msg)

                    await manager.broadcast_to_users(
                        member_ids,
                        {
                            "type": "message",
                            "message": {
                                "id": msg.id,
                                "conversation_id": msg.conversation_id,
                                "sender_id": msg.sender_id,
                                "sender_username": username,
                                "content": msg.content,
                                "message_type": msg.message_type,
                                "created_at": msg.created_at.isoformat(),
                                "edited_at": None,
                            },
                        },
                    )

                elif event_type == "typing":
                    others = [uid for uid in member_ids if uid != user_id]
                    await manager.broadcast_to_users(
                        others,
                        {
                            "type": "typing",
                            "conversation_id": conversation_id,
                            "user_id": user_id,
                            "username": username,
                            "is_typing": bool(data.get("is_typing", True)),
                        },
                    )
    except WebSocketDisconnect:
        is_last = manager.disconnect(user_id, websocket)
        if is_last:
            async with AsyncSessionLocal() as db:
                user_res = await db.execute(select(User).where(User.id == user_id))
                u = user_res.scalar_one_or_none()
                if u is not None:
                    u.is_online = False
                    await db.commit()
