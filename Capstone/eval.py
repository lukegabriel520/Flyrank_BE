"""Deterministic retrieval evaluation over the seeded database fixtures."""

import asyncio
import math

from sqlalchemy import select

from app.db.models import Embedding, Image, Post
from app.db.session import SessionFactory
from app.services.matching import MATCH_THRESHOLD, same_concept
from scripts.fixtures import EVAL_LABELS, TENANT_ID


def cosine_similarity(left: list[float], right: list[float]) -> float:
    numerator = sum(a * b for a, b in zip(left, right, strict=True))
    left_norm = math.sqrt(sum(value * value for value in left))
    right_norm = math.sqrt(sum(value * value for value in right))
    return numerator / (left_norm * right_norm)


async def evaluate() -> tuple[int, int]:
    correct = 0
    async with SessionFactory() as session:
        images = list(
            (
                await session.execute(
                    select(Image, Embedding.vector)
                    .join(
                        Embedding,
                        (Embedding.image_id == Image.id)
                        & (Embedding.tenant_id == TENANT_ID),
                    )
                    .where(Image.tenant_id == TENANT_ID)
                )
            ).all()
        )
        for post_id, expected_image_id in EVAL_LABELS.items():
            post = await session.scalar(
                select(Post).where(Post.tenant_id == TENANT_ID, Post.id == post_id)
            )
            if post is None or post.embedding is None:
                raise RuntimeError("Seed fixtures missing; run `python -m scripts.seed` first")

            ranked = sorted(
                (
                    (image, cosine_similarity(list(post.embedding), list(vector)))
                    for image, vector in images
                ),
                key=lambda candidate: candidate[1],
                reverse=True,
            )
            predicted = next(
                (
                    image.id
                    for image, score in ranked[:10]
                    if score >= MATCH_THRESHOLD
                    and same_concept(post.expected_category, image.category or "")
                ),
                None,
            )
            correct += predicted == expected_image_id

    return correct, len(EVAL_LABELS)


async def main() -> None:
    numerator, denominator = await evaluate()
    percentage = (numerator / denominator * 100) if denominator else 0
    print(
        f"Top-1 Precision: {numerator}/{denominator} "
        f"({percentage:.2f}%)"
    )
    print("Total spent: $0.00")


if __name__ == "__main__":
    asyncio.run(main())
