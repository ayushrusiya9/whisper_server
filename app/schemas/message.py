from datetime import datetime

from pydantic import BaseModel, Field


class MessageCreate(BaseModel):
    content: str = Field(min_length=1, max_length=5000)
    message_type: str = Field(default="text", pattern="^(text|image|file)$")


class MessageOut(BaseModel):
    id: int
    conversation_id: int
    sender_id: int | None
    sender_username: str | None = None
    content: str
    message_type: str
    created_at: datetime
    edited_at: datetime | None = None

    model_config = {"from_attributes": True}
