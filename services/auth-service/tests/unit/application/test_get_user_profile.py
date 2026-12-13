import pytest
import uuid
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.application.queries.get_user_profile import GetUserProfileHandler, GetUserProfileQuery
from app.domain.exceptions import UserNotFoundError


@pytest.mark.asyncio
async def test_get_profile_returns_correct_data(user_repo, token_store, token_service):
    await RegisterUserHandler(user_repo).handle(
        RegisterUserCommand(
            email="lisa@example.com",
            password="password123",
            first_name="Lisa",
            last_name="Test",
        )
    )
    tokens  = await LoginUserHandler(user_repo, token_store, token_service).handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )
    payload = token_service.decode_token(tokens.access_token)
    handler = GetUserProfileHandler(user_repo)

    dto = await handler.handle(GetUserProfileQuery(user_id=uuid.UUID(payload["sub"])))

    assert dto.email      == "lisa@example.com"
    assert dto.first_name == "Lisa"
    assert dto.last_name  == "Test"
    assert dto.full_name  == "Lisa Test"
    assert dto.role       == "user"


@pytest.mark.asyncio
async def test_get_profile_unknown_user_raises(user_repo):
    handler = GetUserProfileHandler(user_repo)

    with pytest.raises(UserNotFoundError):
        await handler.handle(GetUserProfileQuery(user_id=uuid.uuid4()))