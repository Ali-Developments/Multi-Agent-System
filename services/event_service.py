from datetime import timedelta
import asyncio
import hashlib
from sqlalchemy import select, or_, text
from database.connection import transaction, engine
from database.models import Event, now


class WorkflowBusy(Exception):
    """Another process is already executing this durable event."""


async def execute_event(event_key, operation):
    """Serialize inline API and worker execution, including after lease expiry.

    A transaction-scoped PostgreSQL advisory lock is released on cancellation,
    process exit, or connection loss. No pooled session lock can leak.
    """
    lock_id = int.from_bytes(hashlib.sha256(event_key.encode()).digest()[:8], 'big', signed=True)
    with engine().begin() as connection:
        if not connection.scalar(text('SELECT pg_try_advisory_xact_lock(:key)'), {'key': lock_id}):
            raise WorkflowBusy('Review already running. Refresh to see persisted progress.')
        with transaction() as db:
            event = db.scalar(select(Event).where(Event.event_key == event_key).with_for_update())
            if event is None:
                raise ValueError('Workflow event is missing')
            if event.status == 'done':
                return event.result
            if event.status != 'running':
                event.attempts += 1
            event.status = 'running'
            event.error = None
            event.lease_until = now() + timedelta(minutes=15)
            event_id = event.id
        try:
            async with asyncio.timeout(600):
                result = await operation()
            finish_job(event_id, result=result)
            return result
        except BaseException:
            finish_job(event_id, error='workflow_execution_failed')
            raise


def claim_job():
    with transaction() as db:
        event = db.scalar(select(Event).where(Event.kind.in_(["submission", "onboarding"]),
            Event.attempts < 3, or_(Event.status == "pending",
                (Event.status == "running") & (Event.lease_until < now())))
            .order_by(Event.created_at).with_for_update(skip_locked=True).limit(1))
        if event is None:
            return None
        event.status = "running"
        event.attempts += 1
        event.lease_until = now() + timedelta(minutes=15)
        return event


def finish_job(event_id, *, result=None, error=None):
    with transaction() as db:
        event = db.get(Event, event_id)
        event.status = "failed" if error and event.attempts >= 3 else "pending" if error else "done"
        event.error = error
        event.result = result
        event.lease_until = None
