from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Header

from app.core.config import get_settings
from app.providers.ai import AIProvider, FakeProvider, GeminiProvider

TenantId = Annotated[UUID, Header(alias="X-Tenant-ID")]


@lru_cache
def get_provider() -> AIProvider:
    settings = get_settings()
    if settings.ai_provider == "fake":
        return FakeProvider(settings.embedding_dimension)
    return GeminiProvider(settings)
