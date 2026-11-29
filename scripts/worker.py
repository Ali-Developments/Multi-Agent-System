import asyncio
from core.registry import default_registry
from core.orchestrator import onboard, submission_graph
from services.event_service import claim_job, finish_job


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
                    result = (await onboard(event.session_id, registry)).model_dump(mode="json")
                else:
                    result = await submission_graph(registry).ainvoke(event.payload)
            finish_job(event.id, result=result)
        except Exception:
            finish_job(event.id, error="workflow_execution_failed")


if __name__ == "__main__":
    asyncio.run(main())
