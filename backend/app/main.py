import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from google.adk.sessions import BaseSessionService, InMemorySessionService
from opentelemetry import trace
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.sdk.trace import TracerProvider

from app.agents.registry import AgentRegistry
from app.agents.runner import PortfolioAgentRunner
from app.api import agent as agent_router
from app.api import health as health_router
from app.api import leads as leads_router
from app.api import sessions as sessions_router
from app.api import shares as shares_router
from app.config import Settings, get_settings
from app.knowledge_loader import load_knowledge_base
from app.services.email_notifier import LeadEmailNotifier
from app.services.rate_limiter import RateLimiter
from app.storage.base import PortfolioRepository
from app.storage.memory import InMemoryRepository
from app.telemetry import configure_logging, configure_tracing

logger = logging.getLogger(__name__)


def create_app(
    *,
    settings: Settings | None = None,
    repo_override: PortfolioRepository | None = None,
    adk_session_service_override: BaseSessionService | None = None,
) -> FastAPI:
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)
    configure_tracing(cfg)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Fail-fast Pydantic validation of all 6 YAML knowledge files
        kb = load_knowledge_base(cfg.knowledge_dir)
        firestore_client = None

        if repo_override is not None and adk_session_service_override is not None:
            repo = repo_override
            adk_sessions = adk_session_service_override
        elif cfg.storage_backend == "firestore":
            from google.cloud.firestore_v1 import AsyncClient

            from app.storage.adk_session_service import FirestoreSessionService
            from app.storage.firestore_repo import FirestoreRepository

            firestore_client = AsyncClient(
                project=cfg.google_cloud_project,
                database=cfg.firestore_database,
            )
            repo = repo_override or FirestoreRepository(
                client=firestore_client,
                session_ttl_days=cfg.session_ttl_days,
                share_ttl_days=cfg.share_ttl_days,
            )
            adk_sessions = adk_session_service_override or FirestoreSessionService(
                client=firestore_client,
                ttl_days=cfg.session_ttl_days,
            )
        else:
            repo = repo_override or InMemoryRepository(
                session_ttl_days=cfg.session_ttl_days,
                share_ttl_days=cfg.share_ttl_days,
            )
            adk_sessions = adk_session_service_override or InMemorySessionService()

        registry = AgentRegistry(settings=cfg, kb=kb)
        runner = PortfolioAgentRunner(
            registry=registry,
            adk_session_service=adk_sessions,
            repo=repo,
        )

        app.state.settings = cfg
        app.state.kb = kb
        app.state.repo = repo
        app.state.adk_session_service = adk_sessions
        app.state.registry = registry
        app.state.agent_runner = runner
        app.state.rate_limiter = RateLimiter(repo=repo, settings=cfg)
        app.state.email_notifier = LeadEmailNotifier(settings=cfg)

        logger.info(
            "obruno-agent ready (env=%s, storage=%s, cases=%d)",
            cfg.app_env,
            cfg.storage_backend,
            len(kb.cases.cases),
        )
        try:
            yield
        finally:
            if firestore_client is not None:
                firestore_client.close()
            provider = trace.get_tracer_provider()
            if isinstance(provider, TracerProvider):
                provider.force_flush(timeout_millis=3000)
                provider.shutdown()

    app = FastAPI(
        title="obruno.dev Agent API",
        version="0.1.0",
        lifespan=lifespan,
        max_body_size=32 * 1024,
        docs_url="/docs" if cfg.app_env != "production" else None,
        openapi_url="/openapi.json" if cfg.app_env != "production" else None,
        redoc_url=None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Visitor-Id", "X-Client-Ip"],
    )

    app.include_router(health_router.router)
    app.include_router(agent_router.router)
    app.include_router(sessions_router.router)
    app.include_router(shares_router.router)
    app.include_router(leads_router.router)

    FastAPIInstrumentor.instrument_app(app, excluded_urls="health,ready")
    return app


app = create_app()
