import pytest
from fastapi.testclient import TestClient
from unittest.mock import AsyncMock

from app.main import app
from app.core.dependencies import (
    get_user_repo,
    get_token_store,
    get_token_service,
)
from tests.fakes.fake_user_repo import FakeUserRepo
from tests.fakes.fake_token_store import FakeTokenStore
from app.application.services.token_service import TokenService


@pytest.fixture
def fake_user_repo():
    return FakeUserRepo()


@pytest.fixture
def fake_token_store():
    return FakeTokenStore()


@pytest.fixture
def client(fake_user_repo, fake_token_store):
    """TestClient с подменёнными зависимостями"""
    app.dependency_overrides[get_user_repo]    = lambda: fake_user_repo
    app.dependency_overrides[get_token_store]  = lambda: fake_token_store
    app.dependency_overrides[get_token_service] = lambda: TokenService()

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()