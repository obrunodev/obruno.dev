from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, status

from app.api.agent import ChatQuotaDep
from app.api.deps import RepoDep, VisitorIdDep
from app.schemas.api import SAFE_ID_PATTERN, ShareCreateRequest, ShareResponse

router = APIRouter(prefix="/api/v1/shares", tags=["shares"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_shared_report(
    body: ShareCreateRequest,
    _visitor_id: VisitorIdDep,
    _quota: ChatQuotaDep,
    repo: RepoDep,
) -> ShareResponse:
    return await repo.create_share(body)


@router.get("/{share_token}")
async def get_shared_report(
    share_token: Annotated[str, Path(pattern=SAFE_ID_PATTERN)],
    repo: RepoDep,
) -> ShareResponse:
    record = await repo.get_share(share_token)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Shared report not found or expired.",
        )
    return record
