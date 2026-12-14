import re
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status
from google.adk.sessions import BaseSessionService

from app.agents.runner import PortfolioAgentRunner
from app.config import Settings
from app.schemas.knowledge import KnowledgeBase
from app.services.email_notifier import LeadEmailNotifier
from app.services.rate_limiter import RateLimiter
from app.storage.base import PortfolioRepository

_VISITOR_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,80}$")
_IP_RE = re.compile(r"^[0-9a-fA-F:.]{3,45}$")


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_knowledge_base(request: Request) -> KnowledgeBase:
    return request.app.state.kb  # type: ignore[no-any-return]


def get_repository(request: Request) -> PortfolioRepository:
    return request.app.state.repo  # type: ignore[no-any-return]


def get_adk_session_service(request: Request) -> BaseSessionService:
    return request.app.state.adk_session_service  # type: ignore[no-any-return]


def get_agent_runner(request: Request) -> PortfolioAgentRunner:
    return request.app.state.agent_runner  # type: ignore[no-any-return]


def get_rate_limiter(request: Request) -> RateLimiter:
    return request.app.state.rate_limiter  # type: ignore[no-any-return]


def get_email_notifier(request: Request) -> LeadEmailNotifier:
    return request.app.state.email_notifier  # type: ignore[no-any-return]


def get_visitor_id(
    x_visitor_id: Annotated[str | None, Header(alias="X-Visitor-Id")] = None,
) -> str:
    if not x_visitor_id or not _VISITOR_ID_RE.match(x_visitor_id):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Missing or invalid X-Visitor-Id header.",
        )
    return x_visitor_id


def get_client_rate_key(
    request: Request,
    x_client_ip: Annotated[str | None, Header(alias="X-Client-Ip")] = None,
) -> str:
    """Use the BFF-overwritten trusted client IP (independent of rotating visitor cookies)."""
    if x_client_ip:
        candidate = x_client_ip.strip()
        if _IP_RE.match(candidate):
            return candidate
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
KnowledgeDep = Annotated[KnowledgeBase, Depends(get_knowledge_base)]
RepoDep = Annotated[PortfolioRepository, Depends(get_repository)]
AdkSessionServiceDep = Annotated[BaseSessionService, Depends(get_adk_session_service)]
AgentRunnerDep = Annotated[PortfolioAgentRunner, Depends(get_agent_runner)]
RateLimiterDep = Annotated[RateLimiter, Depends(get_rate_limiter)]
EmailNotifierDep = Annotated[LeadEmailNotifier, Depends(get_email_notifier)]
VisitorIdDep = Annotated[str, Depends(get_visitor_id)]
ClientRateKeyDep = Annotated[str, Depends(get_client_rate_key)]
