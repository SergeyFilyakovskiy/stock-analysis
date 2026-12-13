import pytest
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.application.commands.refresh_token import RefreshTokenCommand, RefreshTokenHandler
from app.domain.exceptions import InvalidTokenError


async def get_tokens(user_repo, token_store, token_service):
    await RegisterUserHandler(user_repo).handle(
        RegisterUserCommand(email="lisa@example.com", password="password123")
    )
    return await LoginUserHandler(user_repo, token_store, token_service).handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )


@pytest.mark.asyncio
async def test_refresh_returns_new_token_pair(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = RefreshTokenHandler(user_repo, token_store, token_service)

    new_tokens = await handler.handle(
        RefreshTokenCommand(refresh_token=tokens.refresh_token)
    )

    assert new_tokens.access_token  != tokens.access_token
    assert new_tokens.refresh_token != tokens.refresh_token


@pytest.mark.asyncio
async def test_refresh_old_token_invalid_after_rotation(user_repo, token_store, token_service):
    """После rotation старый refresh token должен быть невалиден"""
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = RefreshTokenHandler(user_repo, token_store, token_service)

    await handler.handle(RefreshTokenCommand(refresh_token=tokens.refresh_token))

    # Старый токен больше не принимается
    with pytest.raises(InvalidTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token=tokens.refresh_token))


@pytest.mark.asyncio
async def test_refresh_invalid_token_raises(user_repo, token_store, token_service):
    handler = RefreshTokenHandler(user_repo, token_store, token_service)

    with pytest.raises(InvalidTokenError):
        await handler.handle(RefreshTokenCommand(refresh_token="invalid.token"))


@pytest.mark.asyncio
async def test_refresh_with_access_token_raises(user_repo, token_store, token_service):
    """Access token не должен приниматься как refresh"""
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = RefreshTokenHandler(user_repo, token_store, token_service)

    with pytest.raises(InvalidTokenError, match="Not a refresh token"):
        await handler.handle(RefreshTokenCommand(refresh_token=tokens.access_token))