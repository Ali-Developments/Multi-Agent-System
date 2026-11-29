"""Verify cross-connection workflow exclusion against real PostgreSQL."""
import asyncio
import hashlib
import os
from uuid import uuid4
import pytest
from sqlalchemy import text
from database.connection import engine
from services.event_service import execute_event, WorkflowBusy


@pytest.mark.skipif(os.getenv('RUN_DATABASE_TESTS') != '1', reason='Requires PostgreSQL')
def test_workflow_lock_excludes_concurrent_process_and_releases():
    key = f'integration-lock:{uuid4()}'
    lock_id = int.from_bytes(hashlib.sha256(key.encode()).digest()[:8], 'big', signed=True)

    async def forbidden_operation():
        pytest.fail('Contended or nonexistent event must never call an agent')

    with engine().begin() as connection:
        connection.execute(text('SELECT pg_advisory_xact_lock(:key)'), {'key': lock_id})
        with pytest.raises(WorkflowBusy):
            asyncio.run(execute_event(key, forbidden_operation))
    # Lock released: the next call reaches event validation instead of Busy.
    with pytest.raises(ValueError, match='Workflow event is missing'):
        asyncio.run(execute_event(key, forbidden_operation))
