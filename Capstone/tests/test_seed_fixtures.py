from scripts.fixtures import (
    DIMENSION,
    FOX_IMAGE_ID,
    FOX_POST_ID,
    POST_FIXTURES,
    WOLF_IMAGE_ID,
    ZERO_MATCH_POST_ID,
    image_fixtures,
)


def test_seed_fixture_is_complete_and_deterministic() -> None:
    images = image_fixtures()
    assert len(images) == 50
    assert len({image.id for image in images}) == 50
    assert len({image.external_id for image in images}) == 50
    assert all(
        image.url.startswith(
            ("https://images.unsplash.com/", "https://images.pexels.com/")
        )
        for image in images
    )
    assert all(len(image.vector) == DIMENSION for image in images)

    fox = next(image for image in images if image.id == FOX_IMAGE_ID)
    wolf = next(image for image in images if image.id == WOLF_IMAGE_ID)
    fox_post = next(post for post in POST_FIXTURES if post[0] == FOX_POST_ID)
    zero_post = next(post for post in POST_FIXTURES if post[0] == ZERO_MATCH_POST_ID)

    assert fox.category == "fox"
    assert "Vulpes vulpes" in fox.caption
    assert wolf.category == "wolf"
    assert fox.vector == fox_post[3]
    assert not any(image.vector == zero_post[3] for image in images)
