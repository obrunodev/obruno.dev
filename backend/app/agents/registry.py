import json
import os
from typing import Any

from google.adk.agents import LlmAgent
from google.adk.agents.context import Context
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.adk.tools.agent_tool import AgentTool
from google.adk.tools.base_tool import BaseTool
from google.genai import types

from app.agents.guardrails import check_input_guardrail, sanitize_currency_pricing
from app.agents.prompts import (
    CONCIERGE_INSTRUCTION,
    JOB_FIT_INSTRUCTION,
    PROJECT_ARCHITECT_INSTRUCTION,
)
from app.agents.telemetry_context import current_trace_collector
from app.agents.tools import build_portfolio_tools
from app.config import Settings
from app.schemas.agent import JobFitReport, ProjectBlueprint, PromptSnapshot, TokenUsage
from app.schemas.knowledge import KnowledgeBase


def _extract_system_instruction(llm_request: LlmRequest) -> str:
    cfg = llm_request.config
    if cfg is None or cfg.system_instruction is None:
        return ""
    sys_inst = cfg.system_instruction
    if isinstance(sys_inst, str):
        return sys_inst
    if isinstance(sys_inst, types.Content) and sys_inst.parts:
        return "\n".join(p.text for p in sys_inst.parts if isinstance(p.text, str))
    return str(sys_inst)


def _extract_last_user_text(llm_request: LlmRequest) -> str:
    for content in reversed(llm_request.contents or []):
        if content.role == "user" and content.parts:
            texts = [p.text for p in content.parts if isinstance(p.text, str)]
            if texts:
                return "\n".join(texts)
    return ""


def _build_sanitized_prompt_snapshot(llm_request: LlmRequest, tools_summary: str) -> PromptSnapshot:
    system_txt = _extract_system_instruction(llm_request).strip()
    if len(system_txt) > 1200:
        system_txt = system_txt[:1200].rstrip() + "\n... [sanitized for preview]"
    user_txt = _extract_last_user_text(llm_request).strip()
    if len(user_txt) > 900:
        user_txt = user_txt[:900].rstrip() + "..."
    return PromptSnapshot(
        system=system_txt,
        user=user_txt,
        tools_and_context=tools_summary,
    )


def before_model_guardrail_and_trace(
    callback_context: Context,
    llm_request: LlmRequest,
) -> LlmResponse | None:
    """Google ADK before_model_callback: enforces safety guardrails and streams live flowchart trace."""
    collector = current_trace_collector.get()
    if collector is None:
        return None

    agent_name = getattr(callback_context, "agent_name", collector.agent_name)
    is_sub = agent_name != collector.agent_name

    # Run deterministic guardrail once on entry before any model tokens are spent
    if not any(n.kind == "guardrail" for n in collector.nodes):
        collector.start_timer("guardrail")
        decision = check_input_guardrail(
            collector.user_input,
            max_chars=collector.max_chars,
            locale=collector.locale,
            allow_project_pricing_context=collector.allow_project_pricing_context,
        )
        g_ms = collector.stop_timer_ms("guardrail")
        tools_names = sorted((llm_request.tools_dict or {}).keys())
        snapshot = _build_sanitized_prompt_snapshot(
            llm_request,
            f"Registered tools: {', '.join(tools_names) if tools_names else 'none'}",
        )
        collector.prompt_snapshot = snapshot

        if not decision.allowed:
            collector.blocked = True
            collector.record_node(
                node_id=collector.next_node_id("guard"),
                kind="guardrail",
                type_label="before_model_callback",
                name="guardrail_check()",
                sub=f"code={decision.code} · 0 tokens",
                status="blocked",
                latency_ms=g_ms,
                has_prompt=True,
                prompt_preview=PromptSnapshot(
                    system=snapshot.system,
                    user=collector.user_input[:500],
                    tools_and_context=f"Execution halted at before_model_callback: {decision.reason}",
                ),
            )
            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part.from_text(text=decision.user_message)],
                )
            )

        collector.record_node(
            node_id=collector.next_node_id("guard"),
            kind="guardrail",
            type_label="before_model_callback",
            name="guardrail_check()",
            sub=f"locale={collector.locale} · ok",
            status="done",
            latency_ms=g_ms,
            has_prompt=False,
        )
        collector.record_node(
            node_id=collector.next_node_id("agent"),
            kind="agent",
            type_label="LlmAgent",
            name=agent_name,
            sub=f"model={llm_request.model or collector.model_name}",
            status="done",
            latency_ms=2,
            has_prompt=True,
            prompt_preview=snapshot,
        )

    # Record live Vertex AI LLM call start
    llm_node_id = collector.next_node_id("llm")
    collector.start_timer(llm_node_id)
    tools_ctx = (
        "\n".join(
            f"{obs['tool']}({obs['args']}) -> {obs['preview']}"
            for obs in collector.tool_observations[-6:]
        )
        if collector.tool_observations
        else f"Registered tools: {', '.join(sorted((llm_request.tools_dict or {}).keys()))}"
    )
    snap = _build_sanitized_prompt_snapshot(llm_request, tools_ctx)
    collector.prompt_snapshot = snap

    stage_label = (
        "Consultando Vertex AI..." if collector.locale == "pt-BR" else "Calling Vertex AI..."
    )
    collector.emit_status("analyzing", stage_label)
    collector.record_node(
        node_id=llm_node_id,
        kind="sub_agent" if is_sub else "llm",
        type_label=f"Sub-Agent · {agent_name}" if is_sub else "Vertex AI",
        name=str(llm_request.model or collector.model_name),
        sub="streaming..." if not is_sub else f"{agent_name} · running",
        status="running",
        latency_ms=0,
        has_prompt=True,
        prompt_preview=snap,
    )
    return None


def after_model_telemetry_and_guardrail(
    callback_context: Context,
    llm_response: LlmResponse,
) -> LlmResponse | None:
    """Google ADK after_model_callback: captures token telemetry and strips accidental currency quotes."""
    collector = current_trace_collector.get()
    if collector is None:
        return None

    # Ignore partial chunks for final node metrics
    if llm_response.partial:
        return None

    in_tok = 0
    out_tok = 0
    if llm_response.usage_metadata is not None:
        in_tok = int(getattr(llm_response.usage_metadata, "prompt_token_count", 0) or 0)
        out_tok = int(getattr(llm_response.usage_metadata, "candidates_token_count", 0) or 0)

    collector.tokens.input_tokens += in_tok
    collector.tokens.output_tokens += out_tok
    collector.tokens.total_tokens = collector.tokens.input_tokens + collector.tokens.output_tokens

    # Update the most recent running llm/sub_agent node
    running_llm = next(
        (
            n
            for n in reversed(collector.nodes)
            if n.kind in ("llm", "sub_agent") and n.status == "running"
        ),
        None,
    )
    if running_llm is not None:
        ms = collector.stop_timer_ms(running_llm.node_id)
        node_tokens = TokenUsage(
            input_tokens=in_tok, output_tokens=out_tok, total_tokens=in_tok + out_tok
        )
        collector.record_node(
            node_id=running_llm.node_id,
            kind=running_llm.kind,
            type_label=running_llm.type_label,
            name=running_llm.name,
            sub=f"{in_tok} in · {out_tok} out" if (in_tok or out_tok) else "completed",
            status="done",
            latency_ms=ms,
            tokens=node_tokens,
            has_prompt=True,
            prompt_preview=collector.prompt_snapshot,
        )

    # Hard output guardrail: strip accidental currency values from non-tool text responses
    if llm_response.content and llm_response.content.parts:
        modified = False
        new_parts: list[types.Part] = []
        for part in llm_response.content.parts:
            if isinstance(part.text, str) and part.text:
                sanitized = sanitize_currency_pricing(part.text, collector.locale)
                if sanitized != part.text:
                    modified = True
                    new_parts.append(types.Part.from_text(text=sanitized))
                else:
                    new_parts.append(part)
            else:
                new_parts.append(part)
        if modified:
            return LlmResponse(
                content=types.Content(role=llm_response.content.role or "model", parts=new_parts),
                usage_metadata=llm_response.usage_metadata,
                finish_reason=llm_response.finish_reason,
                turn_complete=llm_response.turn_complete,
            )

    return None


def before_tool_trace(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: Context,
) -> dict[str, Any] | None:
    """Google ADK before_tool_callback: records live tool invocation on the ADK flowchart."""
    collector = current_trace_collector.get()
    if collector is None:
        return None

    tool_name = getattr(tool, "name", str(tool))
    # Ignore internal ADK schema-response helper tools from noisy display
    if tool_name == "set_model_response":
        return None

    node_id = collector.next_node_id("tool")
    collector.start_timer(f"tool:{node_id}")
    is_agent_tool = tool_name in ("JobFitAgent", "ProjectArchitectAgent")
    args_preview = json.dumps(args, ensure_ascii=False)[:140]
    stage_label = (
        f"Executando {tool_name}..." if collector.locale == "pt-BR" else f"Running {tool_name}..."
    )
    collector.emit_status("consulting_profile", stage_label)
    collector.record_node(
        node_id=node_id,
        kind="sub_agent" if is_agent_tool else "tool",
        type_label="AgentTool" if is_agent_tool else "FunctionTool",
        name=f"{tool_name}()",
        sub=args_preview if args_preview != "{}" else "knowledge/*.yaml",
        status="running",
        latency_ms=0,
        tool_io={"args": args},
    )
    return None


def after_tool_trace(
    tool: BaseTool,
    args: dict[str, Any],
    tool_context: Context,
    tool_response: dict[str, Any],
) -> dict[str, Any] | None:
    """Google ADK after_tool_callback: finalizes tool node latency and captures sanitized I/O."""
    collector = current_trace_collector.get()
    if collector is None:
        return None

    tool_name = getattr(tool, "name", str(tool))
    if tool_name == "set_model_response":
        return None

    # Match oldest running node for this tool (FIFO safe for parallel tool calls)
    running_tool = next(
        (n for n in collector.nodes if n.name == f"{tool_name}()" and n.status == "running"),
        None,
    )
    ms = collector.stop_timer_ms(f"tool:{running_tool.node_id}") if running_tool else 1
    preview_str = json.dumps(tool_response, ensure_ascii=False)[:320]
    collector.tool_observations.append(
        {
            "tool": tool_name,
            "args": json.dumps(args, ensure_ascii=False)[:100],
            "preview": preview_str,
            "raw_response": tool_response,
        }
    )

    if running_tool is not None:
        collector.record_node(
            node_id=running_tool.node_id,
            kind=running_tool.kind,
            type_label=running_tool.type_label,
            name=running_tool.name,
            sub=f"ok · {ms}ms"
            if tool_response.get("ok", True)
            else f"error · {tool_response.get('error', 'unknown')}",
            status="done",
            latency_ms=ms,
            tool_io={
                "args": args,
                "output_preview": preview_str,
            },
        )
    return None


def _build_generate_config(settings: Settings) -> types.GenerateContentConfig:
    kwargs: dict[str, Any] = {
        "temperature": 0.25,
        "max_output_tokens": settings.max_output_tokens,
    }
    if settings.thinking_budget >= 0:
        kwargs["thinking_config"] = types.ThinkingConfig(thinking_budget=settings.thinking_budget)
    return types.GenerateContentConfig(**kwargs)


class AgentRegistry:
    """Builds and exposes the hybrid Google ADK agent topology."""

    def __init__(self, settings: Settings, kb: KnowledgeBase) -> None:
        self.settings = settings
        self.kb = kb

        # Ensure google-genai uses Vertex AI with configured project/location
        if settings.google_genai_use_vertexai:
            os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
            os.environ.setdefault("GOOGLE_CLOUD_PROJECT", settings.google_cloud_project)
            os.environ.setdefault("GOOGLE_CLOUD_LOCATION", settings.google_cloud_location)

        self.tools = build_portfolio_tools(kb)
        gen_cfg = _build_generate_config(settings)

        # Direct Specialist 1: JobFitAgent (schema-enforced JobFitReport)
        self.job_fit_agent = LlmAgent(
            name="JobFitAgent",
            model=settings.model_job_fit,
            description="Evaluates Bruno R. Pianca's honest fit for a specific job description with evidence and real gaps.",
            instruction=JOB_FIT_INSTRUCTION,
            output_schema=JobFitReport,
            generate_content_config=gen_cfg,
            tools=[
                self.tools["get_career_profile"],
                self.tools["get_skills_matrix"],
                self.tools["get_case_study"],
            ],
            before_model_callback=before_model_guardrail_and_trace,
            after_model_callback=after_model_telemetry_and_guardrail,
            before_tool_callback=before_tool_trace,
            after_tool_callback=after_tool_trace,
        )

        # Direct Specialist 2: ProjectArchitectAgent (schema-enforced ProjectBlueprint)
        self.project_architect_agent = LlmAgent(
            name="ProjectArchitectAgent",
            model=settings.model_project_architect,
            description="Architects software or AI project ideas into accessible MVP vs Evolution phases with P/M/G sizing (no currency pricing).",
            instruction=PROJECT_ARCHITECT_INSTRUCTION,
            output_schema=ProjectBlueprint,
            generate_content_config=gen_cfg,
            tools=[
                self.tools["get_service_playbooks"],
                self.tools["get_case_study"],
            ],
            before_model_callback=before_model_guardrail_and_trace,
            after_model_callback=after_model_telemetry_and_guardrail,
            before_tool_callback=before_tool_trace,
            after_tool_callback=after_tool_trace,
        )

        # Lean Sub-Agents wrapped as AgentTools for on-demand delegation from ConciergeRootAgent
        job_fit_delegate = LlmAgent(
            name="JobFitAgent",
            model=settings.model_job_fit,
            description="Use ONLY when the user pastes a job description or explicitly asks for a structured job fit analysis.",
            instruction=JOB_FIT_INSTRUCTION,
            output_schema=JobFitReport,
            generate_content_config=gen_cfg,
            tools=[
                self.tools["get_career_profile"],
                self.tools["get_skills_matrix"],
                self.tools["get_case_study"],
            ],
            before_model_callback=before_model_guardrail_and_trace,
            after_model_callback=after_model_telemetry_and_guardrail,
            before_tool_callback=before_tool_trace,
            after_tool_callback=after_tool_trace,
        )

        project_delegate = LlmAgent(
            name="ProjectArchitectAgent",
            model=settings.model_project_architect,
            description="Use ONLY when the user describes a project idea they want scoped into an MVP blueprint and P/M/G size.",
            instruction=PROJECT_ARCHITECT_INSTRUCTION,
            output_schema=ProjectBlueprint,
            generate_content_config=gen_cfg,
            tools=[
                self.tools["get_service_playbooks"],
                self.tools["get_case_study"],
            ],
            before_model_callback=before_model_guardrail_and_trace,
            after_model_callback=after_model_telemetry_and_guardrail,
            before_tool_callback=before_tool_trace,
            after_tool_callback=after_tool_trace,
        )

        # Hybrid ConciergeRootAgent: fast direct FunctionTools + on-demand AgentTool delegation
        self.concierge_agent = LlmAgent(
            name="ConciergeRootAgent",
            model=settings.model_concierge,
            description="Bruno R. Pianca's dedicated portfolio concierge on obruno.dev.",
            instruction=CONCIERGE_INSTRUCTION,
            generate_content_config=gen_cfg,
            tools=[
                self.tools["get_career_profile"],
                self.tools["get_case_study"],
                self.tools["get_skills_matrix"],
                self.tools["get_service_playbooks"],
                self.tools["get_faq"],
                self.tools["emit_ui_action"],
                AgentTool(agent=job_fit_delegate),
                AgentTool(agent=project_delegate),
            ],
            before_model_callback=before_model_guardrail_and_trace,
            after_model_callback=after_model_telemetry_and_guardrail,
            before_tool_callback=before_tool_trace,
            after_tool_callback=after_tool_trace,
        )
