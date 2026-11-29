from datetime import timedelta
from sqlalchemy import select, or_
from database.connection import transaction
from database.models import Event, now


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
