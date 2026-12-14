import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from app.schemas.agent import ChatMessageRecord, Locale
from app.schemas.api import (
    LeadCreateRequest,
    LeadResponse,
    SessionDetail,
    SessionSummary,
    ShareCreateRequest,
    ShareResponse,
)
from app.storage.base import SessionMode


class InMemoryRepository:
    """Deterministic async in-memory store for tests and offline local development."""

    def __init__(self, session_ttl_days: int = 30, share_ttl_days: int = 30) -> None:
        self._session_ttl_days = session_ttl_days
        self._share_ttl_days = share_ttl_days
        self._sessions: dict[str, dict[str, Any]] = {}
        self._shares: dict[str, ShareResponse] = {}
        self._leads_by_req_id: dict[str, LeadResponse] = {}
        self._leads_by_id: dict[str, LeadResponse] = {}
        self._rate_buckets: dict[str, list[datetime]] = {}

    async def ensure_session(
        self,
        *,
        session_id: str,
        visitor_id: str,
        locale: Locale,
        mode: SessionMode,
        title: str,
    ) -> bool:
        now = datetime.now(UTC)
        existing = self._sessions.get(session_id)
        if existing is None:
            self._sessions[session_id] = {
                "session_id": session_id,
                "visitor_id": visitor_id,
                "locale": locale,
                "mode": mode,
                "title": title[:100],
                "created_at": now,
                "updated_at": now,
                "expires_at": now + timedelta(days=self._session_ttl_days),
                "messages": [],
                "latest_handoff": None,
            }
            return True
        if existing["visitor_id"] != visitor_id:
            return False
        existing["updated_at"] = now
        existing["locale"] = locale
        existing["expires_at"] = now + timedelta(days=self._session_ttl_days)
        return True

    async def append_message(
        self,
        *,
        session_id: str,
        visitor_id: str,
        message: ChatMessageRecord,
        latest_handoff: str | None = None,
    ) -> None:
        session = self._sessions.get(session_id)
        if session is None or session["visitor_id"] != visitor_id:
            return
        now = datetime.now(UTC)
        session["messages"].append(message)
        session["updated_at"] = now
        session["expires_at"] = now + timedelta(days=self._session_ttl_days)
        if latest_handoff:
            session["latest_handoff"] = latest_handoff

    async def list_sessions(self, *, visitor_id: str, limit: int = 20) -> list[SessionSummary]:
        now = datetime.now(UTC)
        items = [
            s
            for s in self._sessions.values()
            if s["visitor_id"] == visitor_id and s["expires_at"] > now
        ]
        items.sort(key=lambda s: s["updated_at"], reverse=True)
        return [
            SessionSummary(
                session_id=s["session_id"],
                title=s["title"],
                mode=s["mode"],
                locale=s["locale"],
                message_count=len(s["messages"]),
                created_at=s["created_at"],
                updated_at=s["updated_at"],
            )
            for s in items[:limit]
        ]

    async def get_session(self, *, session_id: str, visitor_id: str) -> SessionDetail | None:
        s = self._sessions.get(session_id)
        if s is None or s["visitor_id"] != visitor_id or s["expires_at"] <= datetime.now(UTC):
            return None
        return SessionDetail(
            session_id=s["session_id"],
            title=s["title"],
            mode=s["mode"],
            locale=s["locale"],
            created_at=s["created_at"],
            updated_at=s["updated_at"],
            messages=list(s["messages"]),
            latest_handoff=s["latest_handoff"],
        )

    async def delete_session(self, *, session_id: str, visitor_id: str) -> bool:
        s = self._sessions.get(session_id)
        if s is None or s["visitor_id"] != visitor_id:
            return False
        del self._sessions[session_id]
        return True

    async def delete_all_sessions(self, *, visitor_id: str) -> int:
        to_delete = [sid for sid, s in self._sessions.items() if s["visitor_id"] == visitor_id]
        for sid in to_delete:
            del self._sessions[sid]
        return len(to_delete)

    async def create_share(self, req: ShareCreateRequest) -> ShareResponse:
        now = datetime.now(UTC)
        token = secrets.token_urlsafe(12)
        record = ShareResponse(
            share_token=token,
            kind=req.kind,
            locale=req.locale,
            card=req.card,
            summary_text=req.summary_text,
            created_at=now,
            expires_at=now + timedelta(days=self._share_ttl_days),
        )
        self._shares[token] = record
        return record

    async def get_share(self, share_token: str) -> ShareResponse | None:
        record = self._shares.get(share_token)
        if record is None or record.expires_at <= datetime.now(UTC):
            return None
        return record

    async def create_lead(self, req: LeadCreateRequest) -> tuple[LeadResponse, bool]:
        existing = self._leads_by_req_id.get(req.client_request_id)
        if existing is not None:
            return (
                LeadResponse(
                    lead_id=existing.lead_id,
                    status="duplicate",
                    created_at=existing.created_at,
                    notified=existing.notified,
                ),
                False,
            )
        now = datetime.now(UTC)
        lead_id = f"lead_{secrets.token_hex(8)}"
        created = LeadResponse(
            lead_id=lead_id,
            status="created",
            created_at=now,
            notified=False,
        )
        self._leads_by_req_id[req.client_request_id] = created
        self._leads_by_id[lead_id] = created
        return created, True

    async def mark_lead_notified(self, lead_id: str) -> None:
        lead = self._leads_by_id.get(lead_id)
        if lead is not None:
            lead.notified = True

    async def check_and_increment_rate_limit(
        self,
        *,
        bucket_key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        now = datetime.now(UTC)
        cutoff = now - timedelta(seconds=window_seconds)
        events = [ts for ts in self._rate_buckets.get(bucket_key, []) if ts > cutoff]
        if len(events) >= limit:
            self._rate_buckets[bucket_key] = events
            return False, 0
        events.append(now)
        self._rate_buckets[bucket_key] = events
        return True, max(0, limit - len(events))

    async def ping(self) -> bool:
        return True
