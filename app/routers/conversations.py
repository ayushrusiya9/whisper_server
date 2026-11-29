from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.deps import get_current_user
from app.db.session import get_db
from app.models.conversation import Conversation, ConversationMember
from app.models.message import Message
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreate,
    ConversationOut,
    LastMessagePreview,
    MemberOut,
)

router = APIRouter(prefix="/api/conversations", tags=["conversations"])


async def _serialize_conversation(
    conv: Conversation, current_user_id: int, db: AsyncSession
) -> ConversationOut:
    """Build ConversationOut with members, latest message preview, and unread count."""
    members_out = [
        MemberOut(
            user_id=m.user.id,
            username=m.user.username,
            avatar_url=m.user.avatar_url,
            is_online=m.user.is_online,
            role=m.role,
            last_read_at=m.last_read_at,
        )
        for m in conv.members
    ]

    last_msg_res = await db.execute(
        select(Message)
        .where(Message.conversation_id == conv.id)
        .order_by(desc(Message.created_at), desc(Message.id))
        .limit(1)
    )
    last_msg = last_msg_res.scalar_one_or_none()

    my_membership = next((m for m in conv.members if m.user_id == current_user_id), None)
    unread_query = select(func.count(Message.id)).where(
        Message.conversation_id == conv.id,
        Message.sender_id != current_user_id,
    )
    if my_membership and my_membership.last_read_at is not None:
        unread_query = unread_query.where(Message.created_at > my_membership.last_read_at)

    unread_count = (await db.execute(unread_query)).scalar_one()

    return ConversationOut(
        id=conv.id,
        type=conv.type,
        name=conv.name,
        created_at=conv.created_at,
        members=members_out,
        last_message=LastMessagePreview(
            id=last_msg.id,
            sender_id=last_msg.sender_id,
            content=last_msg.content,
            message_type=last_msg.message_type,
            created_at=last_msg.created_at,
        )
        if last_msg
        else None,
        unread_count=unread_count,
    )


@router.get("", response_model=list[ConversationOut])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ConversationOut]:
    """List all conversations the current user belongs to."""
    result = await db.execute(
        select(Conversation)
        .join(ConversationMember)
        .where(ConversationMember.user_id == current_user.id)
        .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
        .order_by(desc(Conversation.created_at))
    )
    conversations = result.scalars().unique().all()
    return [await _serialize_conversation(c, current_user.id, db) for c in conversations]


@router.post("", response_model=ConversationOut, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: ConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ConversationOut:
    """Create a new DM or group conversation (or return existing DM if already present)."""
    all_member_ids = list({current_user.id, *payload.member_ids})

    if payload.type == "dm" and len(all_member_ids) == 2:
        other_id = next(uid for uid in all_member_ids if uid != current_user.id)
        existing_dm = await db.execute(
            select(Conversation)
            .where(Conversation.type == "dm")
            .where(Conversation.members.any(ConversationMember.user_id == current_user.id))
            .where(Conversation.members.any(ConversationMember.user_id == other_id))
            .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
        )
        found = existing_dm.scalar_one_or_none()
        if found is not None:
            return await _serialize_conversation(found, current_user.id, db)

    users_res = await db.execute(select(User.id).where(User.id.in_(all_member_ids)))
    valid_ids = set(users_res.scalars().all())
    if len(valid_ids) != len(all_member_ids):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="One or more member IDs do not exist",
        )

    conv = Conversation(type=payload.type, name=payload.name if payload.type == "group" else None)
    db.add(conv)
    await db.flush()

    for uid in all_member_ids:
        role = "admin" if uid == current_user.id else "member"
        db.add(ConversationMember(conversation_id=conv.id, user_id=uid, role=role))

    await db.commit()

    loaded = await db.execute(
        select(Conversation)
        .where(Conversation.id == conv.id)
        .options(selectinload(Conversation.members).selectinload(ConversationMember.user))
    )
    return await _serialize_conversation(loaded.scalar_one(), current_user.id, db)


@router.post("/{conversation_id}/read", status_code=status.HTTP_204_NO_CONTENT)
async def mark_as_read(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    """Update the current user's last_read_at timestamp for a conversation."""
    result = await db.execute(
        select(ConversationMember).where(
            ConversationMember.conversation_id == conversation_id,
            ConversationMember.user_id == current_user.id,
        )
    )
    membership = result.scalar_one_or_none()
    if membership is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found")

    membership.last_read_at = datetime.now(timezone.utc)
    await db.commit()
