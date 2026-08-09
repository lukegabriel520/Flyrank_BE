from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.providers.ai import AIProvider
from app.repositories import store
from app.services.images import fetch_image


async def enforce_budget(
    session: AsyncSession, tenant_id: UUID, settings: Settings
) -> None:
    calls, tokens = await store.budget_usage(session, tenant_id)
    if calls >= settings.ai_call_budget:
        raise AppError("Tenant AI call budget exceeded", 429)
    if tokens >= settings.ai_token_budget:
        raise AppError("Tenant AI token budget exceeded", 429)


async def process_image(
    session: AsyncSession,
    provider: AIProvider,
    settings: Settings,
    tenant_id: UUID,
    item: dict[str, Any],
) -> None:
    await enforce_budget(session, tenant_id, settings)
    content, mime_type = await fetch_image(item["url"], settings)
    try:
        vision_call = await provider.inspect_image(content, mime_type)
    except Exception:
        await store.add_cost(
            session, tenant_id, "vision_failed", settings.vision_model, 0, 0
        )
        await session.commit()
        raise
    await store.add_cost(
        session,
        tenant_id,
        "vision",
        vision_call.model,
        vision_call.input_tokens,
        vision_call.output_tokens,
    )
    image = await store.upsert_image(
        session,
        tenant_id,
        item["external_id"],
        item["url"],
        vision_call.value.model_dump(),
    )
    if vision_call.value.confidence >= 0.8:
        await enforce_budget(session, tenant_id, settings)
        try:
            embedding_call = await provider.embed(vision_call.value.caption)
        except Exception:
            await store.add_cost(
                session,
                tenant_id,
                "embedding_failed",
                settings.embedding_model,
                0,
                0,
            )
            await session.commit()
            raise
        await store.add_cost(
            session,
            tenant_id,
            "embedding",
            embedding_call.model,
            embedding_call.input_tokens,
            embedding_call.output_tokens,
        )
        await store.upsert_embedding(session, tenant_id, image.id, embedding_call.value)
    await session.commit()


async def process_job(
    session: AsyncSession,
    provider: AIProvider,
    settings: Settings,
    job_id: UUID,
    tenant_id: UUID,
    payload: dict[str, Any],
    starting_progress: int,
) -> None:
    images = payload["images"]
    for index, item in enumerate(images[starting_progress:], start=starting_progress + 1):
        await process_image(session, provider, settings, tenant_id, item)
        await store.set_job_progress(session, tenant_id, job_id, index)
    await store.complete_job(session, tenant_id, job_id)
