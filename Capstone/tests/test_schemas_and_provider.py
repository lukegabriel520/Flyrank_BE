import pytest
from pydantic import ValidationError

from app.providers.ai import FakeProvider
from app.schemas.api import BatchRequest, VisionResult


def valid_vision(**overrides: object) -> dict[str, object]:
    value: dict[str, object] = {
        "subject": "red fox",
        "category": "fox",
        "attributes": ["wildlife"],
        "caption": "A red fox in a field.",
        "confidence": 0.9,
    }
    value.update(overrides)
    return value


def test_vision_result_is_strict_about_extras() -> None:
    with pytest.raises(ValidationError, match="extra_forbidden"):
        VisionResult.model_validate(valid_vision(unexpected=True))


@pytest.mark.parametrize("confidence", [-0.01, 1.01, "0.9", "high"])
def test_vision_result_rejects_invalid_confidence(confidence: object) -> None:
    with pytest.raises(ValidationError):
        VisionResult.model_validate(valid_vision(confidence=confidence))


def test_batch_request_rejects_duplicate_external_ids() -> None:
    with pytest.raises(ValidationError, match="external_id values must be unique"):
        BatchRequest.model_validate(
            {
                "images": [
                    {"external_id": "same", "url": "https://images.unsplash.com/a.jpg"},
                    {"external_id": "same", "url": "https://images.pexels.com/b.jpg"},
                ]
            }
        )


@pytest.mark.asyncio
async def test_fake_provider_is_deterministic_and_768_dimensions() -> None:
    provider = FakeProvider()
    first = await provider.embed("Vulpes vulpes")
    second = await provider.embed("Vulpes vulpes")
    different = await provider.embed("Canis lupus")

    assert first.value == second.value
    assert first.value != different.value
    assert len(first.value) == 768
    assert sum(value * value for value in first.value) == pytest.approx(1.0)

    vision_a = await provider.inspect_image(b"same bytes", "image/jpeg")
    vision_b = await provider.inspect_image(b"same bytes", "image/jpeg")
    assert vision_a == vision_b
