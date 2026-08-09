import hashlib
from dataclasses import dataclass
from typing import Protocol

from google import genai
from google.genai import types

from app.core.config import Settings
from app.schemas.api import VisionResult

VISION_RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "subject": {"type": "string"},
        "category": {"type": "string"},
        "attributes": {"type": "array", "items": {"type": "string"}},
        "caption": {"type": "string"},
        "confidence": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["subject", "category", "attributes", "caption", "confidence"],
}


@dataclass(frozen=True)
class ProviderResult[T]:
    value: T
    model: str
    input_tokens: int = 0
    output_tokens: int = 0


class AIProvider(Protocol):
    async def inspect_image(self, content: bytes, mime_type: str) -> ProviderResult[VisionResult]: ...

    async def embed(self, text: str) -> ProviderResult[list[float]]: ...


class GeminiProvider:
    def __init__(self, settings: Settings) -> None:
        if not settings.gemini_api_key:
            raise RuntimeError("GEMINI_API_KEY is required")
        self.settings = settings
        self.client = genai.Client(api_key=settings.gemini_api_key)

    async def inspect_image(
        self, content: bytes, mime_type: str
    ) -> ProviderResult[VisionResult]:
        response = await self.client.aio.models.generate_content(
            model=self.settings.vision_model,
            contents=[
                "Identify the primary visual subject. Use a concise normalized category.",
                types.Part.from_bytes(data=content, mime_type=mime_type),
            ],
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                # Gemini generateContent accepts a JSON Schema subset. Pydantic's
                # `extra="forbid"` emits `additionalProperties`, unsupported by
                # this endpoint, so strict validation happens immediately below.
                response_schema=VISION_RESPONSE_SCHEMA,
                temperature=0,
            ),
        )
        parsed = response.parsed
        value = parsed if isinstance(parsed, VisionResult) else VisionResult.model_validate(parsed)
        usage = response.usage_metadata
        return ProviderResult(
            value=value,
            model=self.settings.vision_model,
            input_tokens=int(getattr(usage, "prompt_token_count", 0) or 0),
            output_tokens=int(getattr(usage, "candidates_token_count", 0) or 0),
        )

    async def embed(self, text: str) -> ProviderResult[list[float]]:
        token_count = await self.client.aio.models.count_tokens(
            model=self.settings.embedding_model,
            contents=text,
        )
        response = await self.client.aio.models.embed_content(
            model=self.settings.embedding_model,
            contents=text,
            config=types.EmbedContentConfig(
                output_dimensionality=self.settings.embedding_dimension
            ),
        )
        if not response.embeddings or response.embeddings[0].values is None:
            raise RuntimeError("Embedding provider returned no vector")
        return ProviderResult(
            value=list(response.embeddings[0].values),
            model=self.settings.embedding_model,
            input_tokens=int(token_count.total_tokens or 0),
        )


class FakeProvider:
    """Deterministic provider for local development without external calls."""

    def __init__(self, dimension: int = 768) -> None:
        self.dimension = dimension

    async def inspect_image(
        self, content: bytes, mime_type: str
    ) -> ProviderResult[VisionResult]:
        digest = hashlib.sha256(content + mime_type.encode()).hexdigest()
        category = ("fox", "wolf", "bird")[int(digest[:2], 16) % 3]
        return ProviderResult(
            value=VisionResult(
                subject=category,
                category=category,
                attributes=["deterministic", digest[:8]],
                caption=f"A {category} in a deterministic test image.",
                confidence=0.95,
            ),
            model="fake-vision",
        )

    async def embed(self, text: str) -> ProviderResult[list[float]]:
        seed = hashlib.sha256(text.encode()).digest()
        values = [((seed[index % len(seed)] / 255) * 2) - 1 for index in range(self.dimension)]
        magnitude = sum(value * value for value in values) ** 0.5
        return ProviderResult(
            value=[value / magnitude for value in values],
            model="fake-embedding",
        )
