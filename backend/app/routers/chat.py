"""POST /api/chat/stream — NL2SQL 流式问数端点。

流程：
1. 验证 JWT + 会话存在
2. 保存用户消息到 DB
3. 加载最近 N 轮历史构建 API history（含 reasoning_content）
4. 调用 run_nl2sql 产生 SSE 事件
5. 收到 DoneEvent 后将助手消息落库（含 sql_text / query_result / chart_spec）
"""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.jwt_utils import get_current_user
from app.config import settings
from app.db.database import AsyncSessionLocal, get_db
from app.db.models import Conversation, Message
from app.llm.nl2sql_agent import (
    DoneEvent,
    ErrorEvent,
    ReasoningEvent,
    SqlEvent,
    StatusEvent,
    TokenEvent,
    run_nl2sql,
)

router = APIRouter(prefix="/api/chat", tags=["chat"])


class ChatStreamRequest(BaseModel):
    conversation_id: int
    message: str


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


def _build_api_history(messages: list[Message]) -> list[dict[str, Any]]:
    """将 DB 消息列表转换为 PackyAPI 格式（含 reasoning_content）。"""
    out: list[dict[str, Any]] = []
    for m in messages:
        if m.role == "user":
            out.append({"role": "user", "content": m.content or ""})
        elif m.role == "assistant":
            item: dict[str, Any] = {"role": "assistant", "content": m.content or ""}
            if m.reasoning_content:
                item["reasoning_content"] = m.reasoning_content
            out.append(item)
    return out


@router.post("/stream")
async def chat_stream(
    body: ChatStreamRequest,
    _: str = Depends(get_current_user),
) -> StreamingResponse:
    if not settings.llm_configured:
        raise HTTPException(
            status_code=503,
            detail="LLM 未配置：请在 backend/.env 设置 OPENAI_API_KEY",
        )

    # 提前验证会话（在 StreamingResponse 外抛 404）
    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Conversation).where(Conversation.id == body.conversation_id)
        )
        if result.scalar_one_or_none() is None:
            raise HTTPException(status_code=404, detail="会话不存在")

    async def event_generator():
        # 保存用户消息
        async with AsyncSessionLocal() as db:
            user_msg = Message(
                conversation_id=body.conversation_id,
                role="user",
                content=body.message,
            )
            db.add(user_msg)
            await db.commit()

            # 加载历史
            result = await db.execute(
                select(Message)
                .where(Message.conversation_id == body.conversation_id)
                .order_by(Message.created_at.desc())
                .limit(settings.nl2sql_history_limit)
            )
            recent = list(reversed(result.scalars().all()))
            # 去掉刚才存的用户消息本身（最后一条）
            history_msgs = recent[:-1]
            api_history = _build_api_history(history_msgs)

        # 运行 NL2SQL Agent，流式 SSE
        done_event: DoneEvent | None = None
        try:
            async for event in run_nl2sql(body.message, api_history):
                if isinstance(event, StatusEvent):
                    yield _sse("status", {"phase": event.phase})
                elif isinstance(event, ReasoningEvent):
                    yield _sse("reasoning", {"content": event.content})
                elif isinstance(event, TokenEvent):
                    yield _sse("token", {"content": event.content})
                elif isinstance(event, SqlEvent):
                    yield _sse("sql", {"sql": event.sql})
                elif isinstance(event, DoneEvent):
                    done_event = event
                elif isinstance(event, ErrorEvent):
                    yield _sse("error", {"message": event.message})
                    return
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": str(exc)})
            return

        # 落库助手消息
        if done_event:
            async with AsyncSessionLocal() as db:
                assistant_msg = Message(
                    conversation_id=body.conversation_id,
                    role="assistant",
                    content=done_event.content,
                    reasoning_content=done_event.reasoning_content or None,
                    sql_text=done_event.sql or None,
                    query_result_json=(
                        json.dumps(done_event.rows, ensure_ascii=False)
                        if done_event.rows else None
                    ),
                    chart_spec_json=(
                        json.dumps(done_event.chart_spec, ensure_ascii=False)
                        if done_event.chart_spec else None
                    ),
                )
                db.add(assistant_msg)
                # 更新会话标题（首条消息时摘要）
                result = await db.execute(
                    select(Conversation).where(Conversation.id == body.conversation_id)
                )
                conv = result.scalar_one_or_none()
                if conv and conv.title == "新对话":
                    conv.title = body.message[:40]
                await db.commit()
                await db.refresh(assistant_msg)

            yield _sse(
                "done",
                {
                    "content": done_event.content,
                    "reasoning_content": done_event.reasoning_content,
                    "sql": done_event.sql,
                    "rows": done_event.rows,
                    "chart_spec": done_event.chart_spec,
                    "model": done_event.model,
                    "message_id": assistant_msg.id,
                },
            )

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
