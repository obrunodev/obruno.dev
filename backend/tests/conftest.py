from collections.abc import AsyncIterator
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient

from app.config import Settings
from app.main import create_app
from app.storage.memory import InMemoryRepository


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        app_env="test",
        storage_backend="memory",
        enable_cloud_trace=False,
        rate_limit_chat_per_hour=5,
        rate_limit_deep_per_hour=3,
        rate_limit_global_daily=50,
        knowledge_dir=Path(__file__).resolve().parent.parent / "knowledge",
    )


@pytest.fixture
async def api_client(test_settings: Settings) -> AsyncIterator[AsyncClient]:
    repo = InMemoryRepository()
    app = create_app(settings=test_settings, repo_override=repo)
    async with app.router.lifespan_context(app):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            yield client
