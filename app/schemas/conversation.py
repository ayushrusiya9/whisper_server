from datetime import datetime

from pydantic import BaseModel, Field


class MemberOut(BaseModel):
    user_id: int
    username: str
    avatar_url: str | None = None
    is_online: bool
    role: str
    last_read_at: datetime | None = None


class ConversationCreate(BaseModel):
    type: str = Field(default="dm", pattern="^(dm|group)$")
    name: str | None = Field(default=None, max_length=120)
    member_ids: list[int] = Field(min_length=1)


class LastMessagePreview(BaseModel):
    id: int
    sender_id: int | None
    content: str
    message_type: str
    created_at: datetime


class ConversationOut(BaseModel):
    id: int
    type: str
    name: str | None
    created_at: datetime
    members: list[MemberOut]
    last_message: LastMessagePreview | None = None
    unread_count: int = 0
