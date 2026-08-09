import asyncio

from app.api.deps import get_provider
from app.core.config import get_settings
from app.db.session import SessionFactory
from app.repositories import store
from app.services.pipeline import process_job


def safe_error(exc: Exception) -> str:
    settings = get_settings()
    message = f"{type(exc).__name__}: {exc}"
    for secret in (settings.gemini_api_key, settings.database_url):
        if secret:
            message = message.replace(secret, "[REDACTED]")
    return message


async def run_worker() -> None:
    settings = get_settings()
    provider = get_provider()
    while True:
        async with SessionFactory() as session:
            job = await store.claim_job(session)
            if job is None:
                await asyncio.sleep(settings.worker_poll_seconds)
                continue
            try:
                await process_job(
                    session,
                    provider,
                    settings,
                    job.id,
                    job.tenant_id,
                    job.payload,
                    job.progress,
                )
            except Exception as exc:
                job_identity = (
                    job.tenant_id,
                    job.id,
                    job.attempts,
                    job.max_attempts,
                )
                await session.rollback()
                await store.fail_job(
                    session,
                    *job_identity,
                    safe_error(exc),
                )


def main() -> None:
    asyncio.run(run_worker())


if __name__ == "__main__":
    main()
