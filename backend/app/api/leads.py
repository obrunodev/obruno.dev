from fastapi import APIRouter, status

from app.api.deps import EmailNotifierDep, RepoDep
from app.schemas.api import LeadCreateRequest, LeadResponse

router = APIRouter(prefix="/api/v1/leads", tags=["leads"])


@router.post("", status_code=status.HTTP_201_CREATED)
async def create_lead(
    body: LeadCreateRequest,
    repo: RepoDep,
    notifier: EmailNotifierDep,
) -> LeadResponse:
    lead, is_new = await repo.create_lead(body)
    if is_new:
        notified = await notifier.notify(lead.lead_id, body)
        if notified:
            await repo.mark_lead_notified(lead.lead_id)
            lead.notified = True
    return lead
