import asyncio
import contextvars
import time
from dataclasses import dataclass, field
from typing import Any

from app.schemas.agent import (
    ExecutionFlow,
    FlowNode,
    FlowNodeKind,
    FlowNodeStatus,
    Locale,
    PromptSnapshot,
    TokenUsage,
    UIAction,
)


@dataclass
class SSEFrame:
    event: str
    data: dict[str, Any]


@dataclass
class RunTraceCollector:
    """Per-request collector capturing live Google ADK nodes, sanitized prompts, tool I/O, and UI actions."""

    message_id: str
    session_id: str
    locale: Locale
    max_chars: int
    agent_name: str
    model_name: str
    user_input: str
    allow_project_pricing_context: bool = False
    queue: asyncio.Queue[SSEFrame | None] = field(default_factory=asyncio.Queue)
    nodes: list[FlowNode] = field(default_factory=list)
    ui_actions: list[UIAction] = field(default_factory=list)
    tool_observations: list[dict[str, Any]] = field(default_factory=list)
    prompt_snapshot: PromptSnapshot = field(default_factory=PromptSnapshot)
    tokens: TokenUsage = field(default_factory=TokenUsage)
    blocked: bool = False
    started_at: float = field(default_factory=time.perf_counter)
    _active_timers: dict[str, float] = field(default_factory=dict)
    _counter: int = 0
    _last_node_id: str | None = None

    def next_node_id(self, prefix: str) -> str:
        self._counter += 1
        return f"{prefix}_{self._counter}"

    def start_timer(self, key: str) -> None:
        self._active_timers[key] = time.perf_counter()

    def stop_timer_ms(self, key: str) -> int:
        start = self._active_timers.pop(key, None)
        if start is None:
            return 0
        return max(1, int((time.perf_counter() - start) * 1000))

    def emit(self, event: str, data: dict[str, Any]) -> None:
        self.queue.put_nowait(SSEFrame(event=event, data=data))

    def emit_status(self, stage: str, label: str) -> None:
        self.emit("status", {"stage": stage, "label": label})

    def record_node(
        self,
        *,
        node_id: str,
        kind: FlowNodeKind,
        type_label: str,
        name: str,
        sub: str = "",
        status: FlowNodeStatus = "done",
        latency_ms: int = 0,
        tokens: TokenUsage | None = None,
        has_prompt: bool = False,
        prompt_preview: PromptSnapshot | None = None,
        tool_io: dict[str, Any] | None = None,
    ) -> FlowNode:
        existing_idx = next(
            (i for i, n in enumerate(self.nodes) if n.node_id == node_id),
            None,
        )
        parent_id = (
            self.nodes[existing_idx].parent_id if existing_idx is not None else self._last_node_id
        )
        node = FlowNode(
            node_id=node_id,
            parent_id=parent_id,
            kind=kind,
            type_label=type_label,
            name=name,
            sub=sub,
            status=status,
            latency_ms=latency_ms,
            tokens=tokens,
            has_prompt=has_prompt,
            prompt_preview=prompt_preview,
            tool_io=tool_io,
        )
        if existing_idx is not None:
            self.nodes[existing_idx] = node
        else:
            self.nodes.append(node)
            self._last_node_id = node_id

        self.emit(
            "trace",
            {
                "message_id": self.message_id,
                **node.model_dump(mode="json"),
            },
        )
        return node

    def record_ui_action(self, action: UIAction) -> None:
        self.ui_actions.append(action)
        self.emit("ui_action", action.model_dump(mode="json"))

    def total_latency_ms(self) -> int:
        return max(1, int((time.perf_counter() - self.started_at) * 1000))

    def to_execution_flow(self) -> ExecutionFlow:
        return ExecutionFlow(
            agent_name=self.agent_name,
            model_name=self.model_name,
            total_latency_ms=self.total_latency_ms(),
            tokens=self.tokens,
            blocked=self.blocked,
            nodes=list(self.nodes),
            prompt=self.prompt_snapshot,
        )


current_trace_collector: contextvars.ContextVar[RunTraceCollector | None] = contextvars.ContextVar(
    "current_trace_collector",
    default=None,
)
