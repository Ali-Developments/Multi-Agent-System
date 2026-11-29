import asyncio
from core.registry import default_registry
from core.orchestrator import onboard
from services.event_service import claim_job, execute_event, WorkflowBusy
from services.submission_service import process_submission
from uuid import UUID


async def main():
    registry = default_registry()
    while True:
        event = claim_job()
        if not event:
            await asyncio.sleep(2)
            continue
        try:
            async with asyncio.timeout(600):
                if event.kind == "onboarding":
                    async def operation():
                        return (await onboard(event.session_id, registry)).model_dump(mode="json")
                    await execute_event(event.event_key, operation)
                else:
                    await process_submission(UUID(event.payload["submission_id"]), registry)
        except WorkflowBusy:
            # The inline API owns the live lease and will persist the result.
            continue
        except Exception:
            # execute_event persisted retry state without marking developer failure.
            continue


if __name__ == "__main__":
    asyncio.run(main())
