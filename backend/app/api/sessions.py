from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, status
from pydantic import BaseModel

from app.agents.runner import APP_NAME
from app.api.deps import AdkSessionServiceDep, RepoDep, VisitorIdDep
from app.schemas.api import SAFE_ID_PATTERN, SessionDetail, SessionListResponse

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


class DeleteSessionResponse(BaseModel):
    deleted: bool


class DeleteAllSessionsResponse(BaseModel):
    deleted_count: int


@router.get("")
async def list_visitor_sessions(
    visitor_id: VisitorIdDep,
    repo: RepoDep,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
) -> SessionListResponse:
    sessions = await repo.list_sessions(visitor_id=visitor_id, limit=limit)
    return SessionListResponse(sessions=sessions)


@router.get("/{session_id}")
async def get_visitor_session(
    session_id: Annotated[str, Path(pattern=SAFE_ID_PATTERN)],
    visitor_id: VisitorIdDep,
    repo: RepoDep,
) -> SessionDetail:
    detail = await repo.get_session(session_id=session_id, visitor_id=visitor_id)
    if detail is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    return detail


@router.delete("/{session_id}")
async def delete_visitor_session(
    session_id: Annotated[str, Path(pattern=SAFE_ID_PATTERN)],
    visitor_id: VisitorIdDep,
    repo: RepoDep,
    adk_sessions: AdkSessionServiceDep,
) -> DeleteSessionResponse:
    deleted = await repo.delete_session(session_id=session_id, visitor_id=visitor_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found.")
    await adk_sessions.delete_session(
        app_name=APP_NAME,
        user_id=visitor_id,
        session_id=session_id,
    )
    return DeleteSessionResponse(deleted=True)


@router.delete("")
async def delete_all_visitor_sessions(
    visitor_id: VisitorIdDep,
    repo: RepoDep,
    adk_sessions: AdkSessionServiceDep,
) -> DeleteAllSessionsResponse:
    count = await repo.delete_all_sessions(visitor_id=visitor_id)
    adk_list = await adk_sessions.list_sessions(app_name=APP_NAME, user_id=visitor_id)
    for sess in adk_list.sessions:
        await adk_sessions.delete_session(
            app_name=APP_NAME,
            user_id=visitor_id,
            session_id=sess.id,
        )
    return DeleteAllSessionsResponse(deleted_count=count)
