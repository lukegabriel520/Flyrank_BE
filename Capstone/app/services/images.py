from urllib.parse import urlsplit

import httpx

from app.core.config import Settings
from app.core.errors import AppError

ALLOWED_IMAGE_HOSTS = frozenset(
    {"images.unsplash.com", "images.pexels.com"}
)
ALLOWED_MIME_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})


async def fetch_image(url: str, settings: Settings) -> tuple[bytes, str]:
    parsed = urlsplit(url)
    if (
        parsed.scheme != "https"
        or parsed.hostname not in ALLOWED_IMAGE_HOSTS
        or parsed.username is not None
        or parsed.password is not None
        or parsed.port not in {None, 443}
    ):
        raise AppError("Image URL host is not allowed")

    timeout = httpx.Timeout(settings.image_fetch_timeout_seconds)
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=False) as client:
        async with client.stream("GET", url) as response:
            response.raise_for_status()
            mime_type = response.headers.get("content-type", "").split(";")[0].lower()
            if mime_type not in ALLOWED_MIME_TYPES:
                raise AppError("Unsupported image MIME type")
            content_length = response.headers.get("content-length")
            if content_length and int(content_length) > settings.image_max_bytes:
                raise AppError("Image exceeds maximum size")
            chunks: list[bytes] = []
            size = 0
            async for chunk in response.aiter_bytes():
                size += len(chunk)
                if size > settings.image_max_bytes:
                    raise AppError("Image exceeds maximum size")
                chunks.append(chunk)
    return b"".join(chunks), mime_type
