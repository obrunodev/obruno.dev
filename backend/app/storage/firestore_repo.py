import hashlib
import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from google.cloud import firestore
from google.cloud.firestore_v1 import AsyncClient, FieldFilter, async_transactional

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

_SAFE_DOC_ID_RE = re.compile(r"^[a-zA-Z0-9_-]{8,80}$")


def _safe_doc_id(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:40]


def _validate_doc_id(value: str, field_name: str) -> str:
    if not _SAFE_DOC_ID_RE.match(value) or "/" in value or ".." in value:
        raise ValueError(f"Invalid {field_name}: must match ^[a-zA-Z0-9_-]{{8,80}}$")
    return value


class FirestoreRepository:
    """Production Cloud Firestore (Native Mode) repository with 30d TTL policies."""

    def __init__(
        self,
        client: AsyncClient,
        session_ttl_days: int = 30,
        share_ttl_days: int = 30,
    ) -> None:
        self._db = client
        self._session_ttl_days = session_ttl_days
        self._share_ttl_days = share_ttl_days

    async def _batch_delete_subcollection(self, collection_ref: Any) -> None:
        batch = self._db.batch()
        pending = 0
        async for doc in collection_ref.stream():
            batch.delete(doc.reference)
            pending += 1
            if pending >= 400:
                await batch.commit()
                batch = self._db.batch()
                pending = 0
        if pending > 0:
            await batch.commit()

    async def ensure_session(
        self,
        *,
        session_id: str,
        visitor_id: str,
        locale: Locale,
        mode: SessionMode,
        title: str,
    ) -> bool:
        sid = _validate_doc_id(session_id, "session_id")
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=self._session_ttl_days)
        ref = self._db.collection("sessions").document(sid)
        snap = await ref.get()
        if not snap.exists:
            await ref.set(
                {
                    "session_id": sid,
                    "visitor_id": visitor_id,
                    "locale": locale,
                    "mode": mode,
                    "title": title[:100],
                    "message_count": 0,
                    "latest_handoff": None,
                    "created_at": now,
                    "updated_at": now,
                    "expires_at": expires_at,
                }
            )
            return True

        data = snap.to_dict() or {}
        if data.get("visitor_id") != visitor_id:
            return False

        await ref.update(
            {
                "locale": locale,
                "updated_at": now,
                "expires_at": expires_at,
            }
        )
        return True

    async def append_message(
        self,
        *,
        session_id: str,
        visitor_id: str,
        message: ChatMessageRecord,
        latest_handoff: str | None = None,
    ) -> None:
        sid = _validate_doc_id(session_id, "session_id")
        ref = self._db.collection("sessions").document(sid)
        snap = await ref.get()
        if not snap.exists:
            return
        data = snap.to_dict() or {}
        if data.get("visitor_id") != visitor_id:
            return

        now = datetime.now(UTC)
        expires_at = now + timedelta(days=self._session_ttl_days)
        msg_payload = message.model_dump(mode="json")
        msg_payload["created_at_ts"] = now
        msg_payload["expires_at"] = expires_at
        await ref.collection("events").document(message.message_id).set(msg_payload)

        update_fields: dict[str, Any] = {
            "updated_at": now,
            "expires_at": expires_at,
            "message_count": firestore.Increment(1),
        }
        if latest_handoff:
            update_fields["latest_handoff"] = latest_handoff
        await ref.update(update_fields)

    async def list_sessions(self, *, visitor_id: str, limit: int = 20) -> list[SessionSummary]:
        now = datetime.now(UTC)
        query = self._db.collection("sessions").where(
            filter=FieldFilter("visitor_id", "==", visitor_id)
        )
        docs = [doc.to_dict() async for doc in query.stream()]
        valid = [
            d
            for d in docs
            if d and isinstance(d.get("expires_at"), datetime) and d["expires_at"] > now
        ]
        valid.sort(key=lambda d: d.get("updated_at") or now, reverse=True)
        return [
            SessionSummary(
                session_id=d["session_id"],
                title=d.get("title", "Conversa"),
                mode=d.get("mode", "chat"),
                locale=d.get("locale", "pt-BR"),
                message_count=int(d.get("message_count", 0)),
                created_at=d["created_at"],
                updated_at=d["updated_at"],
            )
            for d in valid[:limit]
        ]

    async def get_session(self, *, session_id: str, visitor_id: str) -> SessionDetail | None:
        try:
            sid = _validate_doc_id(session_id, "session_id")
        except ValueError:
            return None
        ref = self._db.collection("sessions").document(sid)
        snap = await ref.get()
        if not snap.exists:
            return None
        d = snap.to_dict() or {}
        if d.get("visitor_id") != visitor_id:
            return None
        expires_at = d.get("expires_at")
        if isinstance(expires_at, datetime) and expires_at <= datetime.now(UTC):
            return None

        raw_events = [doc.to_dict() async for doc in ref.collection("events").stream()]
        messages = [
            ChatMessageRecord.model_validate(item) for item in raw_events if item is not None
        ]
        messages.sort(key=lambda m: m.created_at)
        return SessionDetail(
            session_id=d["session_id"],
            title=d.get("title", "Conversa"),
            mode=d.get("mode", "chat"),
            locale=d.get("locale", "pt-BR"),
            created_at=d["created_at"],
            updated_at=d["updated_at"],
            messages=messages,
            latest_handoff=d.get("latest_handoff"),
        )

    async def delete_session(self, *, session_id: str, visitor_id: str) -> bool:
        try:
            sid = _validate_doc_id(session_id, "session_id")
        except ValueError:
            return False
        ref = self._db.collection("sessions").document(sid)
        snap = await ref.get()
        if not snap.exists:
            return False
        d = snap.to_dict() or {}
        if d.get("visitor_id") != visitor_id:
            return False

        await self._batch_delete_subcollection(ref.collection("events"))
        await ref.delete()
        return True

    async def delete_all_sessions(self, *, visitor_id: str) -> int:
        query = self._db.collection("sessions").where(
            filter=FieldFilter("visitor_id", "==", visitor_id)
        )
        count = 0
        async for doc in query.stream():
            await self._batch_delete_subcollection(doc.reference.collection("events"))
            await doc.reference.delete()
            count += 1
        return count

    async def create_share(self, req: ShareCreateRequest) -> ShareResponse:
        now = datetime.now(UTC)
        expires_at = now + timedelta(days=self._share_ttl_days)
        token = secrets.token_urlsafe(12)
        record = ShareResponse(
            share_token=token,
            kind=req.kind,
            locale=req.locale,
            card=req.card,
            summary_text=req.summary_text,
            created_at=now,
            expires_at=expires_at,
        )
        payload = record.model_dump(mode="json")
        payload["expires_at"] = expires_at
        await self._db.collection("shared_reports").document(token).set(payload)
        return record

    async def get_share(self, share_token: str) -> ShareResponse | None:
        try:
            token = _validate_doc_id(share_token, "share_token")
        except ValueError:
            return None
        snap = await self._db.collection("shared_reports").document(token).get()
        if not snap.exists:
            return None
        d = snap.to_dict() or {}
        expires_at = d.get("expires_at")
        if isinstance(expires_at, datetime) and expires_at <= datetime.now(UTC):
            return None
        return ShareResponse.model_validate(d)

    async def create_lead(self, req: LeadCreateRequest) -> tuple[LeadResponse, bool]:
        doc_id = _safe_doc_id(req.client_request_id)
        ref = self._db.collection("leads").document(doc_id)
        now = datetime.now(UTC)
        transaction = self._db.transaction()

        @async_transactional
        async def _create_in_tx(tx: Any) -> tuple[LeadResponse, bool]:
            snap = await ref.get(transaction=tx)
            if snap.exists:
                existing = snap.to_dict() or {}
                return (
                    LeadResponse(
                        lead_id=existing["lead_id"],
                        status="duplicate",
                        created_at=existing["created_at"],
                        notified=bool(existing.get("notified", False)),
                    ),
                    False,
                )
            lead_id = f"lead_{secrets.token_hex(8)}"
            tx.set(
                ref,
                {
                    "lead_id": lead_id,
                    "client_request_id": req.client_request_id,
                    "name": req.name,
                    "contact": req.contact,
                    "contact_channel": req.contact_channel,
                    "message": req.message,
                    "context_type": req.context_type,
                    "context_summary": req.context_summary,
                    "created_at": now,
                    "notified": False,
                },
            )
            return (
                LeadResponse(
                    lead_id=lead_id,
                    status="created",
                    created_at=now,
                    notified=False,
                ),
                True,
            )

        result: tuple[LeadResponse, bool] = await _create_in_tx(transaction)
        return result

    async def mark_lead_notified(self, lead_id: str) -> None:
        query = (
            self._db.collection("leads")
            .where(filter=FieldFilter("lead_id", "==", lead_id))
            .limit(1)
        )
        async for doc in query.stream():
            await doc.reference.update({"notified": True})

    async def check_and_increment_rate_limit(
        self,
        *,
        bucket_key: str,
        limit: int,
        window_seconds: int,
    ) -> tuple[bool, int]:
        now = datetime.now(UTC)
        window_start = int(now.timestamp()) // window_seconds
        doc_id = _safe_doc_id(f"{bucket_key}:{window_start}")
        ref = self._db.collection("rate_limits").document(doc_id)
        expires_at = now + timedelta(seconds=max(window_seconds * 2, 86400))
        transaction = self._db.transaction()

        @async_transactional
        async def _bump(tx: Any) -> tuple[bool, int]:
            snap = await ref.get(transaction=tx)
            current = int((snap.to_dict() or {}).get("count", 0)) if snap.exists else 0
            if current >= limit:
                return False, 0
            new_count = current + 1
            tx.set(
                ref,
                {
                    "bucket_key": bucket_key,
                    "count": new_count,
                    "updated_at": now,
                    "expires_at": expires_at,
                },
            )
            return True, max(0, limit - new_count)

        result: tuple[bool, int] = await _bump(transaction)
        return result

    async def ping(self) -> bool:
        try:
            await self._db.collection("sessions").limit(1).get()
            return True
        except Exception:
            return False
