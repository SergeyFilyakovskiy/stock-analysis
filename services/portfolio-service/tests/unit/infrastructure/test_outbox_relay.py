import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4
from datetime import datetime, timezone


@pytest.mark.asyncio
async def test_outbox_repo_mark_sent(session):
    from app.infrastructure.db.models import OutboxEventModel
    from app.infrastructure.outbox.outbox_repo import OutboxRepo
    from sqlalchemy import select

    event_id = uuid4()
    session.add(
        OutboxEventModel(
            id=event_id,
            event_type="TransactionAdded",
            payload="{}",
            routing_key="portfolio.transaction.added",
        )
    )
    await session.commit()

    repo = OutboxRepo(session)
    pending = await repo.get_pending()
    assert len(pending) == 1
    assert pending[0].sent_at is None

    await repo.mark_sent([event_id])

    result = await session.execute(
        __import__("sqlalchemy", fromlist=["select"]).select(OutboxEventModel).where(
            OutboxEventModel.id == event_id
        )
    )
    record = result.scalar_one()
    assert record.sent_at is not None


@pytest.mark.asyncio
async def test_outbox_repo_get_pending_excludes_sent(session):
    from app.infrastructure.db.models import OutboxEventModel
    from app.infrastructure.outbox.outbox_repo import OutboxRepo

    sent_id = uuid4()
    pending_id = uuid4()

    session.add(
        OutboxEventModel(
            id=sent_id,
            event_type="Test",
            payload="{}",
            routing_key="test",
            sent_at=datetime.now(timezone.utc),
        )
    )
    session.add(
        OutboxEventModel(
            id=pending_id,
            event_type="Test",
            payload="{}",
            routing_key="test",
        )
    )
    await session.commit()

    repo = OutboxRepo(session)
    pending = await repo.get_pending()
    assert len(pending) == 1
    assert pending[0].id == pending_id