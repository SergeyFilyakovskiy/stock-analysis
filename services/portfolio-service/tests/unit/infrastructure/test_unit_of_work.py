import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

from app.domain.events import TransactionAdded
from decimal import Decimal


@pytest.mark.asyncio
async def test_commit_with_events_adds_outbox_records(session):
    from app.infrastructure.db.unit_of_work import UnitOfWork
    from app.infrastructure.db.models import OutboxEventModel
    from sqlalchemy import select

    uow = UnitOfWork(session)
    event = TransactionAdded(
        portfolio_id=uuid4(),
        ticker="AAPL",
        transaction_type="BUY",
        quantity=Decimal("10"),
        price=Decimal("150"),
    )

    await uow.commit_with_events([event])

    result = await session.execute(select(OutboxEventModel))
    records = result.scalars().all()
    assert len(records) == 1
    assert records[0].event_type == "TransactionAdded"
    assert records[0].sent_at is None


@pytest.mark.asyncio
async def test_commit_with_no_events(session):
    from app.infrastructure.db.unit_of_work import UnitOfWork
    from app.infrastructure.db.models import OutboxEventModel
    from sqlalchemy import select

    uow = UnitOfWork(session)
    await uow.commit_with_events([])

    result = await session.execute(select(OutboxEventModel))
    assert result.scalars().all() == []