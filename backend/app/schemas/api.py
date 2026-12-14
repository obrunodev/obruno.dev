from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.agent import ChatMessageRecord, Locale, MessageCard

SAFE_ID_PATTERN = r"^[a-zA-Z0-9_-]{8,80}$"
AllowedSection = Literal["top", "projects", "contact"]
AllowedCaseSlug = Literal["g30", "epigene", "primo", "obruno"]


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1000)
    current_section: AllowedSection | None = None
    locale: Locale = "pt-BR"
    session_id: str | None = Field(default=None, pattern=SAFE_ID_PATTERN)
    case_slug: AllowedCaseSlug | None = None


class JobFitRequest(BaseModel):
    job_description: str = Field(min_length=10, max_length=4000)
    locale: Locale = "pt-BR"
    session_id: str | None = Field(default=None, pattern=SAFE_ID_PATTERN)


class ProjectBlueprintRequest(BaseModel):
    project_idea: str = Field(min_length=10, max_length=2000)
    refinement: str | None = Field(default=None, max_length=1000)
    locale: Locale = "pt-BR"
    session_id: str | None = Field(default=None, pattern=SAFE_ID_PATTERN)


class SessionSummary(BaseModel):
    session_id: str
    title: str
    mode: Literal["chat", "job_fit", "project_blueprint"] = "chat"
    locale: Locale = "pt-BR"
    message_count: int = 0
    created_at: datetime
    updated_at: datetime


class SessionDetail(BaseModel):
    session_id: str
    title: str
    mode: Literal["chat", "job_fit", "project_blueprint"] = "chat"
    locale: Locale = "pt-BR"
    created_at: datetime
    updated_at: datetime
    messages: list[ChatMessageRecord] = Field(default_factory=list)
    latest_handoff: str | None = None


class SessionListResponse(BaseModel):
    sessions: list[SessionSummary] = Field(default_factory=list)


class ShareCreateRequest(BaseModel):
    kind: Literal["job_fit", "project_blueprint"]
    locale: Locale = "pt-BR"
    card: MessageCard
    summary_text: str = Field(min_length=1, max_length=1500)


class ShareResponse(BaseModel):
    share_token: str
    kind: Literal["job_fit", "project_blueprint"]
    locale: Locale
    card: MessageCard
    summary_text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    expires_at: datetime


class LeadCreateRequest(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    contact: str = Field(min_length=4, max_length=160)
    contact_channel: Literal["email", "whatsapp", "other"] = "other"
    message: str = Field(default="", max_length=3000)
    context_type: Literal["job_fit", "project", "general"] = "general"
    context_summary: str | None = Field(default=None, max_length=2000)
    client_request_id: str = Field(min_length=8, max_length=100)


class LeadResponse(BaseModel):
    lead_id: str
    status: Literal["created", "duplicate"]
    created_at: datetime
    notified: bool = False


class HealthResponse(BaseModel):
    status: Literal["ok"]
    service: str = "obruno-agent"
    env: str


class ReadinessResponse(BaseModel):
    status: Literal["ready", "degraded"]
    knowledge_loaded: bool
    storage_backend: str
    storage_ok: bool
    details: dict[str, Any] = Field(default_factory=dict)
