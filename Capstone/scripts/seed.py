import asyncio

from sqlalchemy import delete
from sqlalchemy.dialects.postgresql import insert

from app.db.models import Embedding, Image, Post, Tag
from app.db.session import SessionFactory
from scripts.fixtures import (
    FORCED_FOX_POST_ID,
    FOX_IMAGE_ID,
    FOX_POST_ID,
    POST_FIXTURES,
    TENANT_ID,
    WOLF_IMAGE_ID,
    ZERO_MATCH_POST_ID,
    image_fixtures,
)


async def seed() -> None:
    images = image_fixtures()
    image_ids = [fixture.id for fixture in images]
    async with SessionFactory() as session:
        for fixture in images:
            await session.execute(
                insert(Image)
                .values(
                    id=fixture.id,
                    tenant_id=TENANT_ID,
                    external_id=fixture.external_id,
                    url=fixture.url,
                    subject=fixture.subject,
                    category=fixture.category,
                    attributes=fixture.attributes,
                    caption=fixture.caption,
                    confidence=fixture.confidence,
                    low_confidence=False,
                )
                .on_conflict_do_update(
                    index_elements=[Image.id],
                    set_={
                        "external_id": fixture.external_id,
                        "url": fixture.url,
                        "subject": fixture.subject,
                        "category": fixture.category,
                        "attributes": fixture.attributes,
                        "caption": fixture.caption,
                        "confidence": fixture.confidence,
                        "low_confidence": False,
                    },
                )
            )
            await session.execute(
                insert(Embedding)
                .values(
                    id=fixture.id,
                    tenant_id=TENANT_ID,
                    image_id=fixture.id,
                    vector=fixture.vector,
                )
                .on_conflict_do_update(
                    index_elements=[Embedding.id],
                    set_={"tenant_id": TENANT_ID, "image_id": fixture.id, "vector": fixture.vector},
                )
            )

        await session.execute(
            delete(Tag).where(Tag.tenant_id == TENANT_ID, Tag.image_id.in_(image_ids))
        )
        session.add_all(
            Tag(
                tenant_id=TENANT_ID,
                image_id=fixture.id,
                name=attribute.lower(),
            )
            for fixture in images
            for attribute in fixture.attributes
        )

        for post_id, category, content, vector in POST_FIXTURES:
            await session.execute(
                insert(Post)
                .values(
                    id=post_id,
                    tenant_id=TENANT_ID,
                    expected_category=category,
                    content=content,
                    embedding=vector,
                )
                .on_conflict_do_update(
                    index_elements=[Post.id],
                    set_={
                        "tenant_id": TENANT_ID,
                        "expected_category": category,
                        "content": content,
                        "embedding": vector,
                    },
                )
            )
        await session.commit()

    base = "http://localhost:8000"
    header = f"-H \"X-Tenant-ID: {TENANT_ID}\""
    print(f"Seeded tenant: {TENANT_ID}")
    print(f"Seeded images: {len(images)}")
    print(f"Fox image: {FOX_IMAGE_ID}")
    print(f"Wolf image: {WOLF_IMAGE_ID}")
    print(f"Fox post: {FOX_POST_ID}")
    print(f"Forced fox-vs-wolf post: {FORCED_FOX_POST_ID}")
    print(f"Zero-match post: {ZERO_MATCH_POST_ID}")
    print("\nExact probes:")
    print(f'curl {header} "{base}/posts/{FOX_POST_ID}/images"')
    print(
        f'curl {header} "{base}/posts/{FORCED_FOX_POST_ID}/images'
        f'?candidate_id={WOLF_IMAGE_ID}"'
    )
    print(f'curl {header} "{base}/posts/{ZERO_MATCH_POST_ID}/images"')
    print(f'curl {header} "{base}/admin/costs"')


if __name__ == "__main__":
    asyncio.run(seed())
