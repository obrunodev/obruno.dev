import re
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from google.adk.events import Event
from google.adk.sessions import BaseSessionService, Session
from google.adk.sessions.base_session_service import GetSessionConfig, ListSessionsResponse
from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore_v1 import AsyncClient, FieldFilter, async_transactional

_SAFE_SEGMENT_RE = re.compile(r"^[a-zA-Z0-9_-]{1,80}$")


def _persistable_state(state: dict[str, Any]) -> dict[str, Any]:
    """Strip ephemeral ADK temp:* keys before persisting to Cloud Firestore."""
    return {k: v for k, v in state.items() if not k.startswith("temp:")}


class FirestoreSessionService(BaseSessionService):
    """Google ADK BaseSessionService backed by Cloud Firestore (Native Mode) with 30d TTL."""

    def __init__(
        self,
        client: AsyncClient,
        collection_name: str = "adk_sessions",
        ttl_days: int = 30,
    ) -> None:
        self._db = client
        self._collection = collection_name
        self._ttl_days = ttl_days

    def _doc_ref(self, app_name: str, user_id: str, session_id: str) -> Any:
        for name, val in (("app_name", app_name), ("user_id", user_id), ("session_id", session_id)):
            if not _SAFE_SEGMENT_RE.match(val) or "/" in val or ".." in val:
                raise ValueError(f"Invalid {name} for FirestoreSessionService")
        doc_id = f"{app_name}__{user_id}__{session_id}"
        return self._db.collection(self._collection).document(doc_id)

    async def create_session(
        self,
        *,
        app_name: str,
        user_id: str,
        state: dict[str, Any] | None = None,
        session_id: str | None = None,
    ) -> Session:
        sid = session_id or f"adk_{secrets.token_hex(8)}"
        now = datetime.now(UTC)
        clean_state = _persistable_state(dict(state or {}))
        session = Session(
            id=sid,
            app_name=app_name,
            user_id=user_id,
            state=clean_state,
            events=[],
            last_update_time=now.timestamp(),
        )
        ref = self._doc_ref(app_name, user_id, sid)
        try:
            await ref.create(
                {
                    "id": sid,
                    "app_name": app_name,
                    "user_id": user_id,
                    "state": clean_state,
                    "events": [],
                    "last_update_time": session.last_update_time,
                    "expires_at": now + timedelta(days=self._ttl_days),
                }
            )
        except AlreadyExists:
            existing = await self.get_session(app_name=app_name, user_id=user_id, session_id=sid)
            if existing is not None:
                return existing
            raise
        return session

    async def get_session(
        self,
        *,
        app_name: str,
        user_id: str,
        session_id: str,
        config: GetSessionConfig | None = None,
    ) -> Session | None:
        try:
            ref = self._doc_ref(app_name, user_id, session_id)
        except ValueError:
            return None
        snap = await ref.get()
        if not snap.exists:
            return None
        data = snap.to_dict() or {}
        expires_at = data.get("expires_at")
        if isinstance(expires_at, datetime) and expires_at <= datetime.now(UTC):
            return None

        raw_events = data.get("events", [])
        events = [Event.model_validate(item) for item in raw_events if isinstance(item, dict)]
        if config is not None:
            if config.after_timestamp is not None:
                events = [e for e in events if e.timestamp >= config.after_timestamp]
            if config.num_recent_events is not None:
                events = events[-config.num_recent_events :]

        return Session(
            id=data["id"],
            app_name=data["app_name"],
            user_id=data["user_id"],
            state=dict(data.get("state") or {}),
            events=events,
            last_update_time=float(data.get("last_update_time", 0.0)),
        )

    async def list_sessions(
        self, *, app_name: str, user_id: str | None = None
    ) -> ListSessionsResponse:
        query = self._db.collection(self._collection).where(
            filter=FieldFilter("app_name", "==", app_name)
        )
        sessions: list[Session] = []
        now = datetime.now(UTC)
        async for doc in query.stream():
            data = doc.to_dict() or {}
            if user_id is not None and data.get("user_id") != user_id:
                continue
            expires_at = data.get("expires_at")
            if isinstance(expires_at, datetime) and expires_at <= now:
                continue
            sessions.append(
                Session(
                    id=data["id"],
                    app_name=data["app_name"],
                    user_id=data["user_id"],
                    state=dict(data.get("state") or {}),
                    events=[],
                    last_update_time=float(data.get("last_update_time", 0.0)),
                )
            )
        return ListSessionsResponse(sessions=sessions)

    async def delete_session(self, *, app_name: str, user_id: str, session_id: str) -> None:
        try:
            ref = self._doc_ref(app_name, user_id, session_id)
        except ValueError:
            return
        await ref.delete()

    async def append_event(self, session: Session, event: Event) -> Event:
        committed = await super().append_event(session=session, event=event)
        if event.partial:
            return committed
        now = datetime.now(UTC)
        session.last_update_time = now.timestamp()
        clean_state = _persistable_state(session.state)
        serialized_event = committed.model_dump(mode="json")
        ref = self._doc_ref(session.app_name, session.user_id, session.id)
        transaction = self._db.transaction()

        @async_transactional
        async def _append_in_tx(tx: Any) -> None:
            snap = await ref.get(transaction=tx)
            existing_events: list[dict[str, Any]] = []
            if snap.exists:
                raw = (snap.to_dict() or {}).get("events", [])
                if isinstance(raw, list):
                    existing_events = raw
            next_events = [*existing_events, serialized_event][-40:]
            tx.set(
                ref,
                {
                    "id": session.id,
                    "app_name": session.app_name,
                    "user_id": session.user_id,
                    "state": clean_state,
                    "events": next_events,
                    "last_update_time": session.last_update_time,
                    "expires_at": now + timedelta(days=self._ttl_days),
                },
                merge=True,
            )

        await _append_in_tx(transaction)
        return committed
