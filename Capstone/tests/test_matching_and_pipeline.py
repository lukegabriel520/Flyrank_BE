from uuid import uuid4

import pytest

from app.core.config import Settings
from app.core.errors import AppError
from app.db.models import Image, Post
from app.services import pipeline
from app.services.matching import (
    NO_MATCH_REASON,
    mismatch,
    normalize_category,
    same_concept,
)


def test_fox_wolf_mismatch_has_exact_reason() -> None:
    post = Post(expected_category="red fox", content="Vulpes vulpes")
    image = Image(external_id="wolf", url="https://images.unsplash.com/wolf.jpg", category="wolf")

    result = mismatch(post, image)

    assert result is not None
    assert result.status == "REJECTED"
    assert result.reason == "Category mismatch: expected fox, detected wolf"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Vulpes vulpes", "fox"),
        ("red fox", "fox"),
        ("Vulpes vulpes / red fox", "fox"),
        ("FOX", "fox"),
    ],
)
def test_fox_concept_canonicalization(value: str, expected: str) -> None:
    assert normalize_category(value) == expected
    assert same_concept(value, "fox")


def test_low_similarity_reason_is_stable() -> None:
    assert NO_MATCH_REASON == "Similarity score below threshold 0.75"


@pytest.mark.asyncio
async def test_budget_guard_rejects_call_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    async def usage(*_: object) -> tuple[int, int]:
        return 2, 0

    monkeypatch.setattr(pipeline.store, "budget_usage", usage)
    settings = Settings(ai_call_budget=2, ai_token_budget=100)

    with pytest.raises(AppError, match="call budget exceeded") as caught:
        await pipeline.enforce_budget(object(), uuid4(), settings)  # type: ignore[arg-type]
    assert caught.value.status_code == 429


@pytest.mark.asyncio
async def test_budget_guard_rejects_token_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    async def usage(*_: object) -> tuple[int, int]:
        return 1, 100

    monkeypatch.setattr(pipeline.store, "budget_usage", usage)
    settings = Settings(ai_call_budget=2, ai_token_budget=100)

    with pytest.raises(AppError, match="token budget exceeded"):
        await pipeline.enforce_budget(object(), uuid4(), settings)  # type: ignore[arg-type]
