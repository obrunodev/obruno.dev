from collections.abc import AsyncIterable, Callable, Coroutine
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.sse import EventSourceResponse, ServerSentEvent

from app.api.deps import AgentRunnerDep, ClientRateKeyDep, RateLimiterDep, VisitorIdDep
from app.schemas.api import ChatRequest, JobFitRequest, ProjectBlueprintRequest
from app.services.rate_limiter import RateLimitExceededError

router = APIRouter(prefix="/api/v1", tags=["agent"])


def require_quota(
    kind: Literal["chat", "deep"],
) -> Callable[[RateLimiterDep, ClientRateKeyDep], Coroutine[Any, Any, None]]:
    """FastAPI dependency enforcing rate limits BEFORE opening the SSE EventSourceResponse."""

    async def _check(
        rate_limiter: RateLimiterDep,
        client_key: ClientRateKeyDep,
    ) -> None:
        try:
            await rate_limiter.enforce(client_key=client_key, kind=kind)
        except RateLimitExceededError as exc:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail={
                    "code": "rate_limited",
                    "message": "Limite temporário atingido. Aguarde alguns minutos ou use o Contato.",
                    "scope": exc.scope,
                },
                headers={"Retry-After": str(exc.retry_after_seconds)},
            ) from exc

    return _check


ChatQuotaDep = Annotated[None, Depends(require_quota("chat"))]
DeepQuotaDep = Annotated[None, Depends(require_quota("deep"))]


@router.post("/agent/chat", response_class=EventSourceResponse)
async def stream_agent_chat(
    body: ChatRequest,
    visitor_id: VisitorIdDep,
    runner: AgentRunnerDep,
    _quota: ChatQuotaDep,
) -> AsyncIterable[ServerSentEvent]:
    extra_parts: list[str] = []
    if body.current_section:
        extra_parts.append(f"Current portfolio section: {body.current_section}")
    if body.case_slug:
        extra_parts.append(
            f"Focus specifically on case study slug='{body.case_slug}' using get_case_study."
        )
    extra_context = "\n".join(extra_parts) if extra_parts else None

    async for frame in runner.stream_turn(
        visitor_id=visitor_id,
        mode="chat",
        user_text=body.message,
        locale=body.locale,
        session_id=body.session_id,
        extra_context=extra_context,
    ):
        yield ServerSentEvent(data=frame.data, event=frame.event)


@router.post("/studio/job-fit", response_class=EventSourceResponse)
async def stream_job_fit(
    body: JobFitRequest,
    visitor_id: VisitorIdDep,
    runner: AgentRunnerDep,
    _quota: DeepQuotaDep,
) -> AsyncIterable[ServerSentEvent]:
    async for frame in runner.stream_turn(
        visitor_id=visitor_id,
        mode="job_fit",
        user_text=body.job_description,
        locale=body.locale,
        session_id=body.session_id,
    ):
        yield ServerSentEvent(data=frame.data, event=frame.event)


@router.post("/studio/project-blueprint", response_class=EventSourceResponse)
async def stream_project_blueprint(
    body: ProjectBlueprintRequest,
    visitor_id: VisitorIdDep,
    runner: AgentRunnerDep,
    _quota: DeepQuotaDep,
) -> AsyncIterable[ServerSentEvent]:
    async for frame in runner.stream_turn(
        visitor_id=visitor_id,
        mode="project_blueprint",
        user_text=body.project_idea,
        locale=body.locale,
        session_id=body.session_id,
        refinement_text=body.refinement,
    ):
        yield ServerSentEvent(data=frame.data, event=frame.event)
