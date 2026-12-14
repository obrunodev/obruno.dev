from typing import Literal

from app.config import Settings
from app.storage.base import PortfolioRepository


class RateLimitExceededError(Exception):
    def __init__(self, scope: str, retry_after_seconds: int = 300) -> None:
        super().__init__(f"Rate limit exceeded for {scope}")
        self.scope = scope
        self.retry_after_seconds = retry_after_seconds


class RateLimiter:
    def __init__(self, repo: PortfolioRepository, settings: Settings) -> None:
        self._repo = repo
        self._settings = settings

    async def enforce(
        self,
        *,
        client_key: str,
        kind: Literal["chat", "deep"],
    ) -> None:
        # 1. Per-IP hourly quota FIRST so a single blocked attacker NEVER burns global:daily
        hourly_limit = (
            self._settings.rate_limit_deep_per_hour
            if kind == "deep"
            else self._settings.rate_limit_chat_per_hour
        )
        ok_user, _ = await self._repo.check_and_increment_rate_limit(
            bucket_key=f"ip:{kind}:{client_key}",
            limit=hourly_limit,
            window_seconds=3600,
        )
        if not ok_user:
            raise RateLimitExceededError(scope=f"hourly_{kind}", retry_after_seconds=600)

        # 2. Global daily emergency cap protecting GCP Vertex AI credits
        ok_global, _ = await self._repo.check_and_increment_rate_limit(
            bucket_key="global:daily",
            limit=self._settings.rate_limit_global_daily,
            window_seconds=86400,
        )
        if not ok_global:
            raise RateLimitExceededError(scope="global_daily", retry_after_seconds=3600)
