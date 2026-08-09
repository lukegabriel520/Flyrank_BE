import re
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Image, Post
from app.providers.ai import AIProvider
from app.repositories import store
from app.schemas.api import MatchResponse, VisionResult
from app.services.pipeline import enforce_budget

MATCH_THRESHOLD = 0.75
NO_MATCH_REASON = "Similarity score below threshold 0.75"
SYNONYMS = {
    "canine": {"dog", "puppy"},
    "feline": {"cat", "kitten"},
    "bird": {"avian"},
    "fox": {"red fox", "vulpes vulpes"},
}


def normalize_category(value: str) -> str:
    normalized = re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()
    if not normalized:
        return ""
    for concept, aliases in SYNONYMS.items():
        if normalized == concept or any(alias in normalized for alias in aliases):
            return concept
    return normalized.split()[0]


def same_concept(expected: str, detected: str) -> bool:
    left, right = normalize_category(expected), normalize_category(detected)
    if not left or not right:
        return False
    if left == right:
        return True
    for concept, aliases in SYNONYMS.items():
        group = aliases | {concept}
        if left in group and right in group:
            return True
    return False


def mismatch(post: Post, image: Image) -> MatchResponse | None:
    if same_concept(post.expected_category, image.category or ""):
        return None
    return MatchResponse(
        status="REJECTED",
        reason=(
            f"Category mismatch: expected {normalize_category(post.expected_category)}, "
            f"detected {normalize_category(image.category or 'unknown')}"
        ),
    )


def validate_image(image: Image) -> MatchResponse | None:
    try:
        VisionResult.model_validate(
            {
                "subject": image.subject,
                "category": image.category,
                "attributes": image.attributes,
                "caption": image.caption,
                "confidence": image.confidence,
            }
        )
    except ValidationError:
        return MatchResponse(
            status="REJECTED",
            reason="Invalid or incomplete vision schema",
        )
    if image.low_confidence or (image.confidence or 0) < 0.8:
        return MatchResponse(
            status="REJECTED",
            reason="Image confidence below threshold 0.80",
        )
    return None


async def evaluate_forced(
    session: AsyncSession,
    tenant_id: UUID,
    post_id: UUID,
    image_id: UUID,
) -> MatchResponse:
    post = await store.get_post(session, tenant_id, post_id)
    image = await store.get_image(session, tenant_id, image_id)
    if post is None or image is None:
        raise AppError("Post or image not found", 404)
    rejection = validate_image(image) or mismatch(post, image)
    if rejection:
        await store.record_decision(
            session, tenant_id, post.id, image.id, rejection.status, rejection.reason
        )
        return rejection
    if post.embedding is None:
        rejection = MatchResponse(
            status="REJECTED",
            reason="Post embedding unavailable",
        )
        await store.record_decision(
            session, tenant_id, post.id, image.id, rejection.status, rejection.reason
        )
        return rejection
    score = await store.image_similarity(
        session, tenant_id, image.id, list(post.embedding)
    )
    if score is None or score < MATCH_THRESHOLD:
        rejection = MatchResponse(status="REJECTED", reason=NO_MATCH_REASON, score=score)
        await store.record_decision(
            session,
            tenant_id,
            post.id,
            image.id,
            rejection.status,
            rejection.reason,
            score,
        )
        return rejection
    result = MatchResponse(
        status="APPROVED",
        image_id=image.id,
        score=score,
        explanation=(
            f"Category {normalize_category(image.category or '')} matched "
            f"with similarity {score:.3f}"
        ),
    )
    await store.record_decision(
        session, tenant_id, post.id, image.id, result.status, None, result.score
    )
    return result


async def find_match(
    session: AsyncSession,
    provider: AIProvider,
    settings: Settings,
    tenant_id: UUID,
    post_id: UUID,
) -> MatchResponse:
    post = await store.get_post(session, tenant_id, post_id)
    if post is None:
        raise AppError("Post not found", 404)
    if post.embedding is None:
        await enforce_budget(session, tenant_id, settings)
        try:
            call = await provider.embed(post.content)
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
        post.embedding = call.value
        await store.add_cost(
            session,
            tenant_id,
            "embedding",
            call.model,
            call.input_tokens,
            call.output_tokens,
        )
        await session.commit()
    candidates = await store.ranked_images(session, tenant_id, list(post.embedding))
    for image, score in candidates:
        if (
            score >= MATCH_THRESHOLD
            and validate_image(image) is None
            and mismatch(post, image) is None
        ):
            result = MatchResponse(
                status="SUGGESTED",
                image_id=image.id,
                score=score,
                explanation=(
                    f"Category {normalize_category(image.category or '')} matched "
                    f"with similarity {score:.3f}"
                ),
            )
            await store.record_decision(
                session, tenant_id, post.id, image.id, result.status, None, score
            )
            return result
    await store.record_decision(
        session, tenant_id, post.id, None, "NO_MATCH", NO_MATCH_REASON
    )
    return MatchResponse(status="NO_MATCH", reason=NO_MATCH_REASON)
