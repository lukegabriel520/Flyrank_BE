from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.api.deps import TenantId
from app.core.config import Settings
from app.core.errors import AppError
from app.main import app
from app.schemas.api import ImageInput
from app.services.images import fetch_image


@pytest.mark.parametrize(
    "url",
    [
        "http://images.unsplash.com/photo.jpg",
        "https://example.com/photo.jpg",
        "https://images.unsplash.com.evil.test/photo.jpg",
        "https://user:password@images.unsplash.com/photo.jpg",
        "https://images.unsplash.com:8443/photo.jpg",
    ],
)
def test_image_input_rejects_unsafe_urls(url: str) -> None:
    with pytest.raises(ValidationError, match="allowed public image host"):
        ImageInput(external_id="unsafe", url=url)


@pytest.mark.asyncio
async def test_fetch_image_rejects_unsafe_url_before_network() -> None:
    with pytest.raises(AppError, match="host is not allowed"):
        await fetch_image("https://127.0.0.1/private.jpg", Settings())


def test_health_boundary() -> None:
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_batch_boundary_rejects_unsafe_url() -> None:
    response = TestClient(app).post(
        "/batch/process-images",
        headers={
            "X-Tenant-ID": "00000000-0000-4000-8000-000000000001",
            "Idempotency-Key": "test",
        },
        json={"images": [{"external_id": "bad", "url": "https://example.com/a.jpg"}]},
    )
    assert response.status_code == 422


def test_tenant_helper_requires_and_parses_uuid() -> None:
    tenant_app = FastAPI()

    @tenant_app.get("/tenant")
    async def show_tenant(tenant_id: TenantId) -> dict[str, str]:
        assert isinstance(tenant_id, UUID)
        return {"tenant_id": str(tenant_id)}

    client = TestClient(tenant_app)
    assert client.get("/tenant").status_code == 422
    assert client.get("/tenant", headers={"X-Tenant-ID": "not-a-uuid"}).status_code == 422
    valid = "00000000-0000-4000-8000-000000000001"
    response = client.get("/tenant", headers={"X-Tenant-ID": valid})
    assert response.status_code == 200
    assert response.json() == {"tenant_id": valid}
