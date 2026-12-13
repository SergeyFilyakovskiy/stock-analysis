import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

from app.main import app
from app.core.dependencies import get_current_user_id, get_session, get_uow, get_pnl_cache

TEST_USER_ID = uuid4()


@pytest.fixture
def mock_user_id():
    return TEST_USER_ID


@pytest.fixture(autouse=True)
def override_user(mock_user_id):
    app.dependency_overrides[get_current_user_id] = lambda: mock_user_id
    yield
    app.dependency_overrides.pop(get_current_user_id, None)


@pytest.fixture
def mock_session():
    session = MagicMock()
    session.get = AsyncMock(return_value=None)
    session.execute = AsyncMock(
        return_value=MagicMock(
            scalars=MagicMock(
                return_value=MagicMock(all=MagicMock(return_value=[]))
            )
        )
    )
    session.add = MagicMock()
    session.commit = AsyncMock()
    session.delete = AsyncMock()
    return session


@pytest.fixture
def mock_uow():
    uow = MagicMock()
    uow.portfolios = MagicMock()
    uow.portfolios.get_by_id = AsyncMock(return_value=None)
    uow.portfolios.save = AsyncMock()
    uow.positions = MagicMock()
    uow.positions.get_by_portfolio = AsyncMock(return_value=[])
    uow.positions.save = AsyncMock()
    uow.transactions = MagicMock()
    uow.transactions.save = AsyncMock()
    uow.alerts = MagicMock()
    uow.alerts.get_by_user = AsyncMock(return_value=[])
    uow.alerts.save = AsyncMock()
    uow.commit_with_events = AsyncMock()
    return uow


@pytest_asyncio.fixture
async def client(mock_session, mock_uow):
    from tests.fakes.fake_pnl_cache import FakePnlCache

    app.dependency_overrides[get_session] = lambda: mock_session
    app.dependency_overrides[get_uow] = lambda: mock_uow
    app.dependency_overrides[get_pnl_cache] = lambda: FakePnlCache()

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c

    app.dependency_overrides.clear()