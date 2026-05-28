from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class ConversationCreate(BaseModel):
    title: str = "新对话"


class ConversationUpdate(BaseModel):
    title: str


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    role: str
    content: str | None
    reasoning_content: str | None = None
    sql_text: str | None = None
    query_result_json: str | None = None
    chart_spec_json: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationResponse(BaseModel):
    id: int
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class ConversationDetail(ConversationResponse):
    messages: list[MessageResponse] = []
