from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import (
    AICostLog,
    ApprovalRejection,
    Embedding,
    Image,
    Job,
    Post,
    Suggestion,
    Tag,
)


async def enqueue_job(
    session: AsyncSession,
    tenant_id: UUID,
    idempotency_key: str,
    payload: dict[str, Any],
    max_attempts: int,
) -> Job:
    stmt = (
        insert(Job)
        .values(
            tenant_id=tenant_id,
            idempotency_key=idempotency_key,
            payload=payload,
            total=len(payload["images"]),
            max_attempts=max_attempts,
        )
        .on_conflict_do_nothing(constraint="uq_jobs_tenant_idempotency")
    )
    await session.execute(stmt)
    job = await session.scalar(
        select(Job).where(Job.tenant_id == tenant_id, Job.idempotency_key == idempotency_key)
    )
    assert job is not None
    await session.commit()
    return job


async def get_job(session: AsyncSession, tenant_id: UUID, job_id: UUID) -> Job | None:
    return await session.scalar(select(Job).where(Job.tenant_id == tenant_id, Job.id == job_id))


async def claim_job(session: AsyncSession) -> Job | None:
    now = datetime.now(UTC)
    stale_before = now - timedelta(minutes=10)
    job = await session.scalar(
        select(Job)
        .where(
            Job.available_at <= now,
            or_(
                Job.status == "PENDING",
                (Job.status == "RUNNING") & (Job.locked_at < stale_before),
            ),
        )
        .order_by(Job.created_at)
        .with_for_update(skip_locked=True)
        .limit(1)
    )
    if job is None:
        return None
    job.status = "RUNNING"
    job.attempts += 1
    job.locked_at = now
    await session.commit()
    return job


async def set_job_progress(
    session: AsyncSession, tenant_id: UUID, job_id: UUID, progress: int
) -> None:
    await session.execute(
        update(Job)
        .where(Job.tenant_id == tenant_id, Job.id == job_id)
        .values(progress=progress, updated_at=func.now())
    )
    await session.commit()


async def complete_job(session: AsyncSession, tenant_id: UUID, job_id: UUID) -> None:
    await session.execute(
        update(Job)
        .where(Job.tenant_id == tenant_id, Job.id == job_id)
        .values(status="COMPLETED", progress=Job.total, locked_at=None, error=None)
    )
    await session.commit()


async def fail_job(
    session: AsyncSession,
    tenant_id: UUID,
    job_id: UUID,
    attempts: int,
    max_attempts: int,
    error: str,
) -> None:
    terminal = attempts >= max_attempts
    delay = min(300, 2 ** attempts)
    await session.execute(
        update(Job)
        .where(Job.tenant_id == tenant_id, Job.id == job_id)
        .values(
            status="FAILED" if terminal else "PENDING",
            available_at=datetime.now(UTC) + timedelta(seconds=delay),
            locked_at=None,
            error=error[:2000],
        )
    )
    await session.commit()


async def upsert_image(
    session: AsyncSession,
    tenant_id: UUID,
    external_id: str,
    url: str,
    vision: dict[str, Any],
) -> Image:
    stmt = (
        insert(Image)
        .values(
            tenant_id=tenant_id,
            external_id=external_id,
            url=url,
            subject=vision["subject"],
            category=vision["category"],
            attributes=vision["attributes"],
            caption=vision["caption"],
            confidence=vision["confidence"],
            low_confidence=vision["confidence"] < 0.8,
        )
        .on_conflict_do_update(
            constraint="uq_images_tenant_external",
            set_={
                "url": url,
                "subject": vision["subject"],
                "category": vision["category"],
                "attributes": vision["attributes"],
                "caption": vision["caption"],
                "confidence": vision["confidence"],
                "low_confidence": vision["confidence"] < 0.8,
                "updated_at": func.now(),
            },
        )
        .returning(Image)
    )
    image = (await session.scalars(stmt)).one()
    await session.execute(
        Tag.__table__.delete().where(Tag.tenant_id == tenant_id, Tag.image_id == image.id)
    )
    session.add_all(
        Tag(tenant_id=tenant_id, image_id=image.id, name=tag.lower())
        for tag in vision["attributes"]
    )
    await session.flush()
    return image


async def upsert_embedding(
    session: AsyncSession, tenant_id: UUID, image_id: UUID, vector: list[float]
) -> None:
    await session.execute(
        insert(Embedding)
        .values(tenant_id=tenant_id, image_id=image_id, vector=vector)
        .on_conflict_do_update(
            constraint="uq_embeddings_tenant_image",
            set_={"vector": vector, "updated_at": func.now()},
        )
    )


async def get_post(session: AsyncSession, tenant_id: UUID, post_id: UUID) -> Post | None:
    return await session.scalar(select(Post).where(Post.tenant_id == tenant_id, Post.id == post_id))


async def get_image(session: AsyncSession, tenant_id: UUID, image_id: UUID) -> Image | None:
    return await session.scalar(
        select(Image).where(Image.tenant_id == tenant_id, Image.id == image_id)
    )


async def ranked_images(
    session: AsyncSession, tenant_id: UUID, vector: list[float], limit: int = 10
) -> list[tuple[Image, float]]:
    distance = Embedding.vector.cosine_distance(vector)
    rows = await session.execute(
        select(Image, (1 - distance).label("score"))
        .join(Embedding, (Embedding.image_id == Image.id) & (Embedding.tenant_id == tenant_id))
        .where(Image.tenant_id == tenant_id)
        .order_by(distance)
        .limit(limit)
    )
    return [(image, float(score)) for image, score in rows]


async def image_similarity(
    session: AsyncSession,
    tenant_id: UUID,
    image_id: UUID,
    vector: list[float],
) -> float | None:
    distance = Embedding.vector.cosine_distance(vector)
    score = await session.scalar(
        select(1 - distance).where(
            Embedding.tenant_id == tenant_id,
            Embedding.image_id == image_id,
        )
    )
    return float(score) if score is not None else None


async def record_decision(
    session: AsyncSession,
    tenant_id: UUID,
    post_id: UUID,
    image_id: UUID | None,
    status: str,
    reason: str | None,
    score: float | None = None,
) -> None:
    suggestion_id: UUID | None = None
    if image_id is not None and score is not None:
        suggestion_id = await session.scalar(
            insert(Suggestion)
            .values(
                tenant_id=tenant_id,
                post_id=post_id,
                image_id=image_id,
                score=score,
                status=status,
                reason=reason,
            )
            .on_conflict_do_update(
                constraint="uq_suggestions_post_image",
                set_={
                    "score": score,
                    "status": status,
                    "reason": reason,
                    "updated_at": func.now(),
                },
            )
            .returning(Suggestion.id)
        )
    session.add(
        ApprovalRejection(
            tenant_id=tenant_id,
            post_id=post_id,
            image_id=image_id,
            suggestion_id=suggestion_id,
            decision=status,
            reason=reason,
        )
    )
    await session.commit()


async def add_cost(
    session: AsyncSession,
    tenant_id: UUID,
    operation: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cost_usd: float = 0,
) -> None:
    session.add(
        AICostLog(
            tenant_id=tenant_id,
            provider="fake" if model.startswith("fake-") else "google",
            operation=operation,
            model=model,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cost_usd=cost_usd,
        )
    )
    await session.flush()


async def budget_usage(session: AsyncSession, tenant_id: UUID) -> tuple[int, int]:
    row = (
        await session.execute(
            select(
                func.count(AICostLog.id),
                func.coalesce(func.sum(AICostLog.input_tokens + AICostLog.output_tokens), 0),
            ).where(AICostLog.tenant_id == tenant_id)
        )
    ).one()
    return int(row[0]), int(row[1])


async def list_costs(session: AsyncSession, tenant_id: UUID) -> list[AICostLog]:
    return list(
        await session.scalars(
            select(AICostLog)
            .where(AICostLog.tenant_id == tenant_id)
            .order_by(AICostLog.created_at.desc())
        )
    )
