from typing import Literal, Protocol

from app.schemas.agent import ChatMessageRecord, Locale
from app.schemas.api import (
    LeadCreateRequest,
    LeadResponse,
    SessionDetail,
    SessionSummary,
    ShareCreateRequest,
    ShareResponse,
)

SessionMode = Literal["chat", "job_fit", "project_blueprint"]


class PortfolioRepository(Protocol):
    async def ensure_session(
        self,
        *,
        session_id: str,
        visitor_id: str,
        locale: Locale,
        mode: SessionMode,
        title: str,
    ) -> bool: ...

    async def append_message(
        self,
        *,
        session_id: str,
        visitor_id: str,
        message: ChatMessageRecord,
        latest_handoff: str | None = None,
    ) -> None: ...

    async def list_sessions(self, *, visitor_id: str, limit: int = 20) -> list[SessionSummary]: ...

    async def get_session(self, *, session_id: str, visitor_id: str) -> SessionDetail | None: ...

    async def delete_session(self, *, session_id: str, visitor_id: str) -> bool: ...

    async def delete_all_sessions(self, *, visitor_id: str) -> int: ...

    async def create_share(self, req: ShareCreateRequest) -> ShareResponse: ...

    async def get_share(self, share_token: str) -> ShareResponse | None: ...

    async def create_lead(self, req: LeadCreateRequest) -> tuple[LeadResponse, bool]: ...

    async def mark_lead_notified(self, lead_id: str) -> None: ...

    async def check_and_increment_rate_limit(
        self,
        *,
        bucket_key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int]: ...

    async def ping(self) -> bool: ...
