from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, field_validator


class JobStatus(StrEnum):
    PENDING = "PENDING"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class ImageInput(BaseModel):
    external_id: str = Field(min_length=1, max_length=255)
    url: AnyHttpUrl

    @field_validator("url")
    @classmethod
    def safe_public_image_url(cls, value: AnyHttpUrl) -> AnyHttpUrl:
        if (
            value.scheme != "https"
            or value.host not in {"images.unsplash.com", "images.pexels.com"}
            or value.username is not None
            or value.password is not None
            or value.port not in {None, 443}
        ):
            raise ValueError("url must be HTTPS on an allowed public image host")
        return value


class BatchRequest(BaseModel):
    images: list[ImageInput] = Field(min_length=1, max_length=100)

    @field_validator("images")
    @classmethod
    def unique_external_ids(cls, value: list[ImageInput]) -> list[ImageInput]:
        ids = [item.external_id for item in value]
        if len(ids) != len(set(ids)):
            raise ValueError("external_id values must be unique")
        return value


class JobResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    status: JobStatus
    progress: int
    total: int
    attempts: int
    error: str | None
    created_at: datetime
    updated_at: datetime


class BatchAccepted(BaseModel):
    job_id: UUID
    status: JobStatus


class VisionResult(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    subject: str = Field(min_length=1, max_length=120)
    category: str = Field(min_length=1, max_length=120)
    attributes: list[str] = Field(default_factory=list, max_length=30)
    caption: str = Field(min_length=1, max_length=1000)
    confidence: float = Field(ge=0, le=1)


class MatchResponse(BaseModel):
    status: str
    reason: str | None = None
    explanation: str | None = None
    image_id: UUID | None = None
    score: float | None = None


class CostItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    provider: str
    operation: str
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float
    created_at: datetime


class CostResponse(BaseModel):
    items: list[CostItem]
    total_cost_usd: float
    total_calls: int
    total_tokens: int
