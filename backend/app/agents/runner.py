import asyncio
import json
import logging
import secrets
from collections.abc import AsyncGenerator
from datetime import UTC, datetime

from google.adk.agents import LlmAgent
from google.adk.agents.run_config import RunConfig
from google.adk.runners import Runner
from google.adk.sessions import BaseSessionService
from google.genai import types
from opentelemetry import trace

from app.agents.guardrails import check_input_guardrail, sanitize_currency_pricing
from app.agents.registry import AgentRegistry
from app.agents.telemetry_context import RunTraceCollector, SSEFrame, current_trace_collector
from app.schemas.agent import (
    CardTier,
    ChatMessageRecord,
    JobFitReport,
    Locale,
    MessageCard,
    ProjectBlueprint,
    PromptSnapshot,
)
from app.schemas.knowledge import KnowledgeBase
from app.storage.base import PortfolioRepository, SessionMode

logger = logging.getLogger(__name__)
tracer = trace.get_tracer("obruno-agent")

APP_NAME = "obruno_dev_portfolio"


def sanitize_blueprint(blueprint: ProjectBlueprint, locale: Locale) -> ProjectBlueprint:
    """Enforce no-currency commercial policy across EVERY field of ProjectBlueprint in code."""
    return blueprint.model_copy(
        update={
            "project_title": sanitize_currency_pricing(blueprint.project_title, locale),
            "summary": sanitize_currency_pricing(blueprint.summary, locale),
            "mvp_phase": [sanitize_currency_pricing(item, locale) for item in blueprint.mvp_phase],
            "evolution_phase": [
                sanitize_currency_pricing(item, locale) for item in blueprint.evolution_phase
            ],
            "risks_and_notes": [
                sanitize_currency_pricing(item, locale) for item in blueprint.risks_and_notes
            ],
            "handoff_summary": sanitize_currency_pricing(blueprint.handoff_summary, locale),
        }
    )


def job_fit_to_card(report: JobFitReport, locale: Locale) -> MessageCard:
    pt = locale == "pt-BR"
    tier_map: dict[str, tuple[str, CardTier]] = {
        "high": ("Alta" if pt else "High", "ok"),
        "moderate": ("Moderada" if pt else "Moderate", "warn"),
        "low": ("Baixa" if pt else "Low", "err"),
    }
    label, tier = tier_map[report.fit_level]
    return MessageCard(
        kind="job_fit",
        title=report.role_title[:160],
        badge=f"{label} · {report.fit_score}%",
        badge_tier=tier,
        left_title="Evidências" if pt else "Evidence",
        left_tier="ok",
        left_items=report.strengths_with_proof,
        right_title="Atenção honesta" if pt else "Honest gaps",
        right_tier="err" if report.fit_level == "low" else "warn",
        right_items=report.honest_gaps,
        handoff_summary=report.handoff_summary[:600],
    )


def project_blueprint_to_card(blueprint: ProjectBlueprint, locale: Locale) -> MessageCard:
    clean = sanitize_blueprint(blueprint, locale)
    pt = locale == "pt-BR"
    size_label_map = {
        "P": "Porte P" if pt else "Size S",
        "M": "Porte M" if pt else "Size M",
        "G": "Porte G" if pt else "Size L",
    }
    right_items = [
        f"Stack: {', '.join(clean.recommended_stack)}",
        *clean.evolution_phase,
    ]
    return MessageCard(
        kind="project_blueprint",
        title=clean.project_title[:160],
        badge=size_label_map[clean.size],
        badge_tier="inv",
        left_title="Fase 1 · MVP" if pt else "Phase 1 · MVP",
        left_tier="ok",
        left_items=clean.mvp_phase,
        right_title="Arquitetura & Fase 2" if pt else "Architecture & Phase 2",
        right_tier="warn",
        right_items=right_items,
        handoff_summary=clean.handoff_summary[:600],
    )


def _derive_contextual_card(
    collector: RunTraceCollector,
    kb: KnowledgeBase,
    locale: Locale,
) -> MessageCard | None:
    """Attach a crisp structured card when Concierge invokes specialist tools or knowledge tools."""
    pt = locale == "pt-BR"

    # Prefer specialist AgentTool outputs if Concierge delegated
    for obs in reversed(collector.tool_observations):
        raw = obs.get("raw_response")
        if obs["tool"] == "JobFitAgent" and isinstance(raw, dict):
            payload = raw.get("result", raw)
            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except json.JSONDecodeError:
                    payload = None
            if isinstance(payload, dict):
                try:
                    return job_fit_to_card(JobFitReport.model_validate(payload), locale)
                except Exception:
                    pass

        if obs["tool"] == "ProjectArchitectAgent" and isinstance(raw, dict):
            payload = raw.get("result", raw)
            if isinstance(payload, str):
                try:
                    payload = json.loads(payload)
                except json.JSONDecodeError:
                    payload = None
            if isinstance(payload, dict):
                try:
                    return project_blueprint_to_card(
                        ProjectBlueprint.model_validate(payload), locale
                    )
                except Exception:
                    pass

    tool_names = [obs["tool"] for obs in collector.tool_observations]
    if "get_case_study" in tool_names:
        last_case = next(
            obs for obs in reversed(collector.tool_observations) if obs["tool"] == "get_case_study"
        )
        raw = last_case.get("raw_response") or {}
        if isinstance(raw, dict) and raw.get("ok") and "case" in raw:
            c = raw["case"]
            return MessageCard(
                kind="case_study",
                title=c["title"],
                badge=c["badge"],
                badge_tier="ok",
                left_title="Decisões" if pt else "Decisions",
                left_tier="ok",
                left_items=c["decisions"][:3],
                right_title="Stack",
                right_tier="ok",
                right_items=[", ".join(c["stack"])],
            )
    if "get_skills_matrix" in tool_names:
        core_names = ", ".join(s.name for s in kb.skills.skills.core)
        prod_names = ", ".join(s.name for s in kb.skills.skills.production[:8])
        lang_lines = [
            f"{lang.name.for_locale(locale)}: {lang.honest_note.for_locale(locale)}"
            for lang in kb.profile.languages
        ]
        return MessageCard(
            kind="skills",
            title="Stack & Idiomas" if pt else "Stack & Languages",
            badge="Honesta" if pt else "Honest",
            badge_tier="ok",
            left_title="Core & Produção" if pt else "Core & Production",
            left_tier="ok",
            left_items=[f"Core: {core_names}", f"Cloud & Prod: {prod_names}"],
            right_title="Idiomas" if pt else "Languages",
            right_tier="warn",
            right_items=lang_lines,
        )
    if "get_career_profile" in tool_names:
        exp_lines = [
            f"{e.company} ({e.period.for_locale(locale)}) · {e.role.for_locale(locale)}"
            for e in kb.experience.experiences[:6]
        ]
        edu_lines = [
            f"{ed.institution} ({ed.period}) · {ed.degree.for_locale(locale)}"
            for ed in kb.experience.education
        ]
        return MessageCard(
            kind="experience",
            title="Trajetória & Formação" if pt else "Career & Education",
            badge="2020 – 2026",
            badge_tier="ok",
            left_title="Experiência" if pt else "Experience",
            left_tier="ok",
            left_items=exp_lines,
            right_title="Formação" if pt else "Education",
            right_tier="ok",
            right_items=edu_lines,
        )
    return None


def _parse_json_model[T](raw_text: str, model_cls: type[T]) -> T | None:
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.startswith("json"):
            cleaned = cleaned[4:].strip()
    try:
        return model_cls.model_validate_json(cleaned)  # type: ignore[attr-defined, no-any-return]
    except Exception:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end > start:
            try:
                return model_cls.model_validate_json(cleaned[start : end + 1])  # type: ignore[attr-defined, no-any-return]
            except Exception:
                return None
    return None


class PortfolioAgentRunner:
    """Orchestrates Google ADK execution with live SSE trace streaming and Firestore persistence."""

    def __init__(
        self,
        *,
        registry: AgentRegistry,
        adk_session_service: BaseSessionService,
        repo: PortfolioRepository,
    ) -> None:
        self._registry = registry
        self._adk_session_service = adk_session_service
        self._repo = repo

    async def _ensure_adk_session(self, *, visitor_id: str, session_id: str) -> None:
        existing = await self._adk_session_service.get_session(
            app_name=APP_NAME,
            user_id=visitor_id,
            session_id=session_id,
        )
        if existing is None:
            await self._adk_session_service.create_session(
                app_name=APP_NAME,
                user_id=visitor_id,
                session_id=session_id,
            )

    async def stream_turn(
        self,
        *,
        visitor_id: str,
        mode: SessionMode,
        user_text: str,
        locale: Locale,
        session_id: str | None = None,
        extra_context: str | None = None,
        refinement_text: str | None = None,
    ) -> AsyncGenerator[SSEFrame, None]:
        sid = session_id or f"sess_{secrets.token_hex(8)}"
        user_msg_id = f"u_{secrets.token_hex(6)}"
        asst_msg_id = f"a_{secrets.token_hex(6)}"

        agent_map: dict[SessionMode, tuple[LlmAgent, int, str, bool, int]] = {
            "chat": (
                self._registry.concierge_agent,
                1000,
                self._registry.settings.model_concierge,
                False,
                10,
            ),
            "job_fit": (
                self._registry.job_fit_agent,
                4000,
                self._registry.settings.model_job_fit,
                False,
                6,
            ),
            "project_blueprint": (
                self._registry.project_architect_agent,
                2000,
                self._registry.settings.model_project_architect,
                True,
                6,
            ),
        }
        target_agent, max_chars, model_name, allow_pricing_ctx, max_llm_calls = agent_map[mode]

        # Enforce session ownership before spending tokens: if session belongs to another visitor, allocate fresh sid
        owned = await self._repo.ensure_session(
            session_id=sid,
            visitor_id=visitor_id,
            locale=locale,
            mode=mode,
            title=user_text.strip()[:72] or "Nova conversa",
        )
        if not owned:
            sid = f"sess_{secrets.token_hex(8)}"
            await self._repo.ensure_session(
                session_id=sid,
                visitor_id=visitor_id,
                locale=locale,
                mode=mode,
                title=user_text.strip()[:72] or "Nova conversa",
            )

        collector = RunTraceCollector(
            message_id=asst_msg_id,
            session_id=sid,
            locale=locale,
            max_chars=max_chars,
            agent_name=target_agent.name,
            model_name=model_name,
            user_input=user_text,
            allow_project_pricing_context=allow_pricing_ctx,
        )

        await self._repo.append_message(
            session_id=sid,
            visitor_id=visitor_id,
            message=ChatMessageRecord(
                message_id=user_msg_id,
                role="user",
                text=user_text.strip(),
                created_at=datetime.now(UTC),
            ),
        )

        # Emit initial Input node immediately
        collector.record_node(
            node_id=collector.next_node_id("in"),
            kind="input",
            type_label="Input",
            name="Entrada do usuário" if locale == "pt-BR" else "User Input",
            sub=user_text.strip()[:72],
            status="done",
            latency_ms=1,
        )

        # Validate both primary user_text AND optional refinement_text against guardrails before LLM call
        pre_decision = check_input_guardrail(
            user_text,
            max_chars=max_chars,
            locale=locale,
            allow_project_pricing_context=allow_pricing_ctx,
        )
        if pre_decision.allowed and refinement_text:
            pre_decision = check_input_guardrail(
                refinement_text,
                max_chars=1000,
                locale=locale,
                allow_project_pricing_context=allow_pricing_ctx,
            )

        if not pre_decision.allowed:
            collector.blocked = True
            collector.prompt_snapshot = PromptSnapshot(
                system=str(target_agent.instruction)[:900],
                user=(refinement_text or user_text)[:500],
                tools_and_context=f"Execution halted at before_model_callback: {pre_decision.reason}",
            )
            collector.record_node(
                node_id=collector.next_node_id("guard"),
                kind="guardrail",
                type_label="before_model_callback",
                name="guardrail_check()",
                sub=f"code={pre_decision.code} · 0 tokens",
                status="blocked",
                latency_ms=3,
                has_prompt=True,
                prompt_preview=collector.prompt_snapshot,
            )
            flow = collector.to_execution_flow()
            asst_record = ChatMessageRecord(
                message_id=asst_msg_id,
                role="assistant",
                text=pre_decision.user_message,
                blocked=True,
                flow=flow,
            )
            await self._repo.append_message(
                session_id=sid,
                visitor_id=visitor_id,
                message=asst_record,
            )
            while not collector.queue.empty():
                frame = collector.queue.get_nowait()
                if frame is not None:
                    yield frame
            yield SSEFrame(
                event="error",
                data={
                    "code": "guardrail_blocked",
                    "message": pre_decision.user_message,
                    "message_id": asst_msg_id,
                    "flow": flow.model_dump(mode="json"),
                },
            )
            yield SSEFrame(
                event="done",
                data={
                    "session_id": sid,
                    "message_id": asst_msg_id,
                    "total_latency_ms": collector.total_latency_ms(),
                },
            )
            return

        async def _execute_adk() -> None:
            token = current_trace_collector.set(collector)
            final_text_parts: list[str] = []
            try:
                with tracer.start_as_current_span(f"adk.{target_agent.name}") as span:
                    span.set_attribute("obruno.mode", mode)
                    span.set_attribute("obruno.locale", locale)
                    span.set_attribute("obruno.session_id", sid)

                    await self._ensure_adk_session(visitor_id=visitor_id, session_id=sid)
                    runner = Runner(
                        agent=target_agent,
                        app_name=APP_NAME,
                        session_service=self._adk_session_service,
                    )

                    prompt_body = user_text.strip()
                    if refinement_text:
                        prompt_body = (
                            f"Client refinement request: {refinement_text.strip()}\n\n{prompt_body}"
                        )
                    if extra_context:
                        prompt_body = f"{extra_context}\n\n{prompt_body}"
                    prompt_body = f"[Requested response locale: {locale}]\n{prompt_body}"

                    content = types.Content(
                        role="user",
                        parts=[types.Part.from_text(text=prompt_body)],
                    )

                    async for event in runner.run_async(
                        user_id=visitor_id,
                        session_id=sid,
                        new_message=content,
                        run_config=RunConfig(max_llm_calls=max_llm_calls),
                    ):
                        if event.content and event.content.parts:
                            chunk_texts = [
                                p.text
                                for p in event.content.parts
                                if isinstance(p.text, str) and p.text
                            ]
                            if chunk_texts:
                                chunk = "".join(chunk_texts)
                                if event.partial:
                                    if mode == "chat":
                                        collector.emit(
                                            "delta",
                                            {
                                                "text": sanitize_currency_pricing(chunk, locale),
                                                "message_id": asst_msg_id,
                                            },
                                        )
                                elif event.is_final_response():
                                    final_text_parts.append(chunk)

                    raw_final = "\n".join(final_text_parts).strip()
                    card: MessageCard | None = None
                    display_text = sanitize_currency_pricing(raw_final, locale)
                    handoff_summary: str | None = None

                    if mode == "job_fit":
                        report = _parse_json_model(raw_final, JobFitReport)
                        if report is not None:
                            card = job_fit_to_card(report, locale)
                            display_text = f"{report.summary}\n\n{report.verdict}"
                            handoff_summary = report.handoff_summary
                            collector.emit(
                                "result",
                                {
                                    "kind": "job_fit",
                                    "card": card.model_dump(mode="json"),
                                    "report": report.model_dump(mode="json"),
                                },
                            )
                    elif mode == "project_blueprint":
                        blueprint = _parse_json_model(raw_final, ProjectBlueprint)
                        if blueprint is not None:
                            clean_bp = sanitize_blueprint(blueprint, locale)
                            card = project_blueprint_to_card(clean_bp, locale)
                            display_text = clean_bp.summary
                            handoff_summary = clean_bp.handoff_summary
                            collector.emit(
                                "result",
                                {
                                    "kind": "project_blueprint",
                                    "card": card.model_dump(mode="json"),
                                    "blueprint": clean_bp.model_dump(mode="json"),
                                },
                            )
                    else:
                        card = _derive_contextual_card(collector, self._registry.kb, locale)
                        if card is not None and card.handoff_summary:
                            handoff_summary = card.handoff_summary
                        if card is not None:
                            collector.emit(
                                "result",
                                {"kind": card.kind, "card": card.model_dump(mode="json")},
                            )

                    if not display_text:
                        display_text = (
                            "Não foi possível gerar uma resposta agora. Tente novamente."
                            if locale == "pt-BR"
                            else "Could not generate a response right now. Please try again."
                        )

                    collector.emit(
                        "delta",
                        {"text": display_text, "message_id": asst_msg_id, "replace": True},
                    )

                    collector.record_node(
                        node_id=collector.next_node_id("out"),
                        kind="output",
                        type_label="Output",
                        name=(
                            "Resposta + Card"
                            if (card and locale == "pt-BR")
                            else (
                                "Response + Card"
                                if card
                                else ("Resposta" if locale == "pt-BR" else "Response")
                            )
                        ),
                        sub=f"FirestoreSessionService ({self._registry.settings.session_ttl_days}d)",
                        status="done",
                        latency_ms=8,
                    )

                    flow = collector.to_execution_flow()
                    span.set_attribute("obruno.total_tokens", flow.tokens.total_tokens)
                    span.set_attribute("obruno.total_latency_ms", flow.total_latency_ms)

                    asst_record = ChatMessageRecord(
                        message_id=asst_msg_id,
                        role="assistant",
                        text=display_text,
                        blocked=collector.blocked,
                        card=card,
                        flow=flow,
                        ui_actions=list(collector.ui_actions),
                    )
                    await self._repo.append_message(
                        session_id=sid,
                        visitor_id=visitor_id,
                        message=asst_record,
                        latest_handoff=handoff_summary,
                    )

                    collector.emit(
                        "done",
                        {
                            "session_id": sid,
                            "message_id": asst_msg_id,
                            "total_latency_ms": flow.total_latency_ms,
                            "tokens": flow.tokens.model_dump(mode="json"),
                            "handoff_summary": handoff_summary,
                            "flow": flow.model_dump(mode="json"),
                        },
                    )
            except Exception as exc:
                logger.exception("ADK execution error for session %s", sid)
                err_msg = (
                    "Serviço de IA temporariamente indisponível. Tente novamente em instantes ou use o formulário de Contato."
                    if locale == "pt-BR"
                    else "AI service temporarily unavailable. Please retry in a moment or use the Contact form."
                )
                collector.record_node(
                    node_id=collector.next_node_id("err"),
                    kind="output",
                    type_label="Error",
                    name="upstream_error",
                    sub=type(exc).__name__,
                    status="error",
                    latency_ms=1,
                )
                collector.emit(
                    "error",
                    {
                        "code": "upstream_error",
                        "message": err_msg,
                        "message_id": asst_msg_id,
                    },
                )
                collector.emit(
                    "done",
                    {
                        "session_id": sid,
                        "message_id": asst_msg_id,
                        "total_latency_ms": collector.total_latency_ms(),
                    },
                )
            finally:
                current_trace_collector.reset(token)
                await collector.queue.put(None)

        task = asyncio.create_task(_execute_adk())
        try:
            while True:
                frame = await collector.queue.get()
                if frame is None:
                    break
                yield frame
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)
