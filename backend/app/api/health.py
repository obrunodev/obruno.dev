from fastapi import APIRouter, Response, status

from app.api.deps import KnowledgeDep, RepoDep, SettingsDep
from app.schemas.api import HealthResponse, ReadinessResponse

router = APIRouter(tags=["health"])


@router.get("/health")
async def health(settings: SettingsDep) -> HealthResponse:
    return HealthResponse(status="ok", env=settings.app_env)


@router.get("/ready")
async def ready(
    response: Response,
    settings: SettingsDep,
    kb: KnowledgeDep,
    repo: RepoDep,
) -> ReadinessResponse:
    storage_ok = await repo.ping()
    kb_loaded = bool(kb.profile.name and kb.cases.cases)
    is_ready = storage_ok and kb_loaded
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return ReadinessResponse(
        status="ready" if is_ready else "degraded",
        knowledge_loaded=kb_loaded,
        storage_backend=settings.storage_backend,
        storage_ok=storage_ok,
        details={
            "cases_count": len(kb.cases.cases),
            "experiences_count": len(kb.experience.experiences),
        },
    )
