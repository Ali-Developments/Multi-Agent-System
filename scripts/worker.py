import asyncio
import logging
from uuid import UUID

from core.orchestrator import onboard
from core.registry import default_registry
from services.event_service import WorkflowBusy, claim_job, execute_event
from services.submission_service import process_submission

logger = logging.getLogger("workplace.worker")


async def process_once(registry, *, job_timeout: float = 600.0) -> bool:
    """Claim and run a single pending or expired workflow event. Returns True when a job was claimed."""
    event = claim_job()
    if not event:
        return False

    submission_id = event.payload.get("submission_id") if isinstance(event.payload, dict) else None
    logger.info(
        "Claimed workflow job event_id=%s event_key=%s kind=%s session_id=%s attempt=%s",
        event.id,
        event.event_key,
        event.kind,
        event.session_id,
        event.attempts,
    )
    try:
        async with asyncio.timeout(job_timeout):
            if event.kind == "onboarding":
                async def operation():
                    return (await onboard(event.session_id, registry)).model_dump(mode="json")

                await execute_event(event.event_key, operation)
            else:
                await process_submission(UUID(str(submission_id)), registry)
        logger.info(
            "Completed workflow job event_id=%s event_key=%s kind=%s session_id=%s",
            event.id,
            event.event_key,
            event.kind,
            event.session_id,
        )
    except WorkflowBusy:
        # The inline API owns the live lease and will persist the result.
        logger.info(
            "Deferred workflow job busy under active lock event_id=%s event_key=%s session_id=%s",
            event.id,
            event.event_key,
            event.session_id,
        )
    except asyncio.CancelledError:
        logger.info(
            "Workflow job cancelled during shutdown event_id=%s event_key=%s session_id=%s",
            event.id,
            event.event_key,
            event.session_id,
        )
        raise
    except Exception:
        # execute_event persisted retry state without marking developer failure.
        logger.exception(
            "Workflow job failed event_id=%s event_key=%s kind=%s session_id=%s attempt=%s",
            event.id,
            event.event_key,
            event.kind,
            event.session_id,
            event.attempts,
        )
    return True


async def main(*, poll_interval: float = 2.0, max_iterations: int | None = None):
    registry = default_registry()
    logger.info("Background workflow worker started (poll_interval=%.1fs)", poll_interval)
    iterations = 0
    try:
        while max_iterations is None or iterations < max_iterations:
            iterations += 1
            claimed = await process_once(registry)
            if not claimed:
                await asyncio.sleep(poll_interval)
    except asyncio.CancelledError:
        logger.info("Background workflow worker received cancellation signal; shutting down")
        raise


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    asyncio.run(main())
