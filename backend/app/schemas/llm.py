from pydantic import BaseModel, Field


class ChatMessage(BaseModel):
    role: str = Field(description="system | user | assistant")
    content: str


class ChatRequest(BaseModel):
    messages: list[ChatMessage]
    model: str | None = None
    system_prompt: str | None = None


class ChatResponse(BaseModel):
    content: str
    model: str
    provider: str = "packyapi"


class ModelInfo(BaseModel):
    id: str
    label: str
    description: str


class ModelsResponse(BaseModel):
    provider: str
    base_url: str
    models: list[ModelInfo]
