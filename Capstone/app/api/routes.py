from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import TenantId, get_provider
from app.core.config import get_settings
from app.core.errors import AppError
from app.db.session import get_session
from app.providers.ai import AIProvider
from app.repositories import store
from app.schemas.api import (
    BatchAccepted,
    BatchRequest,
    CostItem,
    CostResponse,
    JobResponse,
    MatchResponse,
)
from app.services.matching import evaluate_forced, find_match

router = APIRouter()
Session = Annotated[AsyncSession, Depends(get_session)]
Provider = Annotated[AIProvider, Depends(get_provider)]


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.post(
    "/batch/process-images",
    response_model=BatchAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
async def process_images(
    body: BatchRequest,
    tenant_id: TenantId,
    session: Session,
    idempotency_key: Annotated[
        str, Header(alias="Idempotency-Key", min_length=1, max_length=255)
    ],
) -> BatchAccepted:
    settings = get_settings()
    job = await store.enqueue_job(
        session,
        tenant_id,
        idempotency_key,
        body.model_dump(mode="json"),
        settings.job_max_attempts,
    )
    return BatchAccepted(job_id=job.id, status=job.status)


@router.get("/batch/jobs/{job_id}", response_model=JobResponse)
async def job_status(job_id: UUID, tenant_id: TenantId, session: Session) -> JobResponse:
    job = await store.get_job(session, tenant_id, job_id)
    if job is None:
        raise AppError("Job not found", 404)
    return JobResponse.model_validate(job)


@router.get(
    "/posts/{post_id}/images",
    response_model=MatchResponse,
    response_model_exclude_none=True,
)
async def post_images(
    post_id: UUID,
    tenant_id: TenantId,
    session: Session,
    provider: Provider,
    candidate_id: Annotated[UUID | None, Query()] = None,
) -> MatchResponse:
    if candidate_id is not None:
        return await evaluate_forced(session, tenant_id, post_id, candidate_id)
    return await find_match(session, provider, get_settings(), tenant_id, post_id)


@router.post(
    "/posts/{post_id}/images/{image_id}/evaluate",
    response_model=MatchResponse,
    response_model_exclude_none=True,
)
async def evaluate_image(
    post_id: UUID,
    image_id: UUID,
    tenant_id: TenantId,
    session: Session,
) -> MatchResponse:
    return await evaluate_forced(session, tenant_id, post_id, image_id)


@router.get("/admin/costs", response_model=CostResponse)
async def costs(tenant_id: TenantId, session: Session) -> CostResponse:
    items = await store.list_costs(session, tenant_id)
    return CostResponse(
        items=[CostItem.model_validate(item) for item in items],
        total_cost_usd=sum(item.cost_usd for item in items),
        total_calls=len(items),
        total_tokens=sum(item.input_tokens + item.output_tokens for item in items),
    )
