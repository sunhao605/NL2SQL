import json
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.config import settings
from app.llm import get_packy_client
from app.schemas.llm import ChatRequest, ChatResponse, ModelInfo, ModelsResponse

router = APIRouter(prefix="/api/llm", tags=["llm"])


@router.get("/models", response_model=ModelsResponse)
async def list_models() -> ModelsResponse:
    return ModelsResponse(
        provider="packyapi",
        base_url=settings.openai_base_url,
        models=[
            ModelInfo(
                id=settings.flash_model,
                label="DeepSeek V4 Flash",
                description="轻量快速，适合对话与简单任务",
            ),
            ModelInfo(
                id=settings.chat_model,
                label="DeepSeek V4 Pro",
                description="推理与 NL2SQL 推荐模型",
            ),
        ],
    )


@router.get("/status")
async def llm_status() -> dict[str, Any]:
    return {
        "configured": settings.llm_configured,
        "base_url": settings.openai_base_url,
        "default_model": settings.default_model,
        "framework": "langchain",
        "integration": "langchain_openai.ChatOpenAI",
    }


@router.post("/chat", response_model=ChatResponse)
async def chat_completion(body: ChatRequest) -> ChatResponse:
    if not settings.llm_configured:
        raise HTTPException(
            status_code=503,
            detail="LLM 未配置：请在 backend/.env 设置 OPENAI_API_KEY（PackyAPI）",
        )

    model = settings.resolve_model(body.model)
    client = get_packy_client()
    messages = [m.model_dump() for m in body.messages]

    try:
        content = await client.ainvoke(
            messages,
            model=model,
            system_prompt=body.system_prompt,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"PackyAPI 调用失败: {exc}") from exc

    return ChatResponse(content=content, model=model)


@router.post("/chat/stream")
async def chat_stream(body: ChatRequest) -> StreamingResponse:
    if not settings.llm_configured:
        raise HTTPException(
            status_code=503,
            detail="LLM 未配置：请在 backend/.env 设置 OPENAI_API_KEY（PackyAPI）",
        )

    model = settings.resolve_model(body.model)
    client = get_packy_client()
    messages = [m.model_dump() for m in body.messages]

    async def event_generator():
        try:
            yield _sse("status", {"phase": "streaming", "model": model})
            async for token in client.astream(
                messages,
                model=model,
                system_prompt=body.system_prompt,
            ):
                yield _sse("token", {"content": token})
            yield _sse("done", {"model": model})
        except Exception as exc:  # noqa: BLE001
            yield _sse("error", {"message": str(exc)})

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


def _sse(event: str, data: dict[str, Any]) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
