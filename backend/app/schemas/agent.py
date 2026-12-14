from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Locale = Literal["pt-BR", "en"]
FlowNodeKind = Literal["input", "guardrail", "agent", "sub_agent", "tool", "llm", "output"]
FlowNodeStatus = Literal["pending", "running", "done", "blocked", "error"]
CardTier = Literal["ok", "warn", "err", "inv"]


class TokenUsage(BaseModel):
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0


class PromptSnapshot(BaseModel):
    system: str = ""
    user: str = ""
    tools_and_context: str = ""


class FlowNode(BaseModel):
    node_id: str
    parent_id: str | None = None
    kind: FlowNodeKind
    type_label: str
    name: str
    sub: str = ""
    status: FlowNodeStatus = "done"
    latency_ms: int = 0
    tokens: TokenUsage | None = None
    has_prompt: bool = False
    prompt_preview: PromptSnapshot | None = None
    tool_io: dict[str, Any] | None = None


class ExecutionFlow(BaseModel):
    agent_name: str
    model_name: str = ""
    total_latency_ms: int = 0
    tokens: TokenUsage = Field(default_factory=TokenUsage)
    blocked: bool = False
    nodes: list[FlowNode] = Field(default_factory=list)
    prompt: PromptSnapshot = Field(default_factory=PromptSnapshot)


class JobFitReport(BaseModel):
    """Structured output schema enforced by JobFitAgent."""

    role_title: str = Field(min_length=2, max_length=140)
    fit_level: Literal["high", "moderate", "low"]
    fit_score: int = Field(ge=0, le=100)
    summary: str = Field(min_length=10, max_length=800)
    strengths_with_proof: list[str] = Field(min_length=1, max_length=6)
    honest_gaps: list[str] = Field(min_length=1, max_length=6)
    verdict: str = Field(min_length=10, max_length=500)
    handoff_summary: str = Field(min_length=10, max_length=500)


class ProjectBlueprint(BaseModel):
    """Structured output schema enforced by ProjectArchitectAgent (never includes currency pricing)."""

    project_title: str = Field(min_length=2, max_length=140)
    size: Literal["P", "M", "G"]
    summary: str = Field(min_length=10, max_length=800)
    mvp_phase: list[str] = Field(min_length=2, max_length=6)
    evolution_phase: list[str] = Field(min_length=1, max_length=5)
    recommended_stack: list[str] = Field(min_length=2, max_length=8)
    risks_and_notes: list[str] = Field(default_factory=list, max_length=4)
    handoff_summary: str = Field(min_length=10, max_length=500)


class MessageCard(BaseModel):
    kind: Literal["job_fit", "project_blueprint", "experience", "skills", "case_study"]
    title: str = Field(min_length=1, max_length=160)
    badge: str = Field(min_length=1, max_length=60)
    badge_tier: CardTier = "ok"
    left_title: str = Field(min_length=1, max_length=80)
    left_tier: CardTier = "ok"
    left_items: list[str] = Field(default_factory=list, max_length=10)
    right_title: str = Field(min_length=1, max_length=80)
    right_tier: CardTier = "warn"
    right_items: list[str] = Field(default_factory=list, max_length=10)
    handoff_summary: str | None = Field(default=None, max_length=600)


class UIAction(BaseModel):
    type: Literal["scroll_to", "open_case", "switch_studio_tab", "prefill_handoff"]
    target: str
    payload: dict[str, Any] | None = None


class ChatMessageRecord(BaseModel):
    message_id: str
    role: Literal["user", "assistant"]
    text: str
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    blocked: bool = False
    card: MessageCard | None = None
    flow: ExecutionFlow | None = None
    ui_actions: list[UIAction] = Field(default_factory=list)
