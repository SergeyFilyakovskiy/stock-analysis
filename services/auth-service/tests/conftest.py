import pytest
from tests.fakes.fake_user_repo import FakeUserRepo
from tests.fakes.fake_token_store import FakeTokenStore
from app.application.services.token_service import TokenService


@pytest.fixture
def user_repo() -> FakeUserRepo:
    return FakeUserRepo()


@pytest.fixture
def token_store() -> FakeTokenStore:
    return FakeTokenStore()


@pytest.fixture
def token_service() -> TokenService:
    return TokenService()