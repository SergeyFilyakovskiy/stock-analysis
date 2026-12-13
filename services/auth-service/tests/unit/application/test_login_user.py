import pytest
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.domain.exceptions import (
    InvalidCredentialsError,
    TooManyAttemptsError,
)


async def register(user_repo, email="lisa@example.com", password="password123"):
    handler = RegisterUserHandler(user_repo)
    await handler.handle(RegisterUserCommand(email=email, password=password))


@pytest.mark.asyncio
async def test_login_success(user_repo, token_store, token_service):
    await register(user_repo)
    handler = LoginUserHandler(user_repo, token_store, token_service)

    tokens = await handler.handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )

    assert tokens.access_token
    assert tokens.refresh_token
    assert tokens.token_type == "bearer"


@pytest.mark.asyncio
async def test_login_wrong_password_raises(user_repo, token_store, token_service):
    await register(user_repo)
    handler = LoginUserHandler(user_repo, token_store, token_service)

    with pytest.raises(InvalidCredentialsError):
        await handler.handle(
            LoginUserCommand(email="lisa@example.com", password="wrongpass")
        )


@pytest.mark.asyncio
async def test_login_unknown_email_raises(user_repo, token_store, token_service):
    handler = LoginUserHandler(user_repo, token_store, token_service)

    with pytest.raises(InvalidCredentialsError):
        await handler.handle(
            LoginUserCommand(email="unknown@example.com", password="password123")
        )


@pytest.mark.asyncio
async def test_login_increments_failed_attempts(user_repo, token_store, token_service):
    await register(user_repo)
    handler = LoginUserHandler(user_repo, token_store, token_service)

    for _ in range(3):
        with pytest.raises(InvalidCredentialsError):
            await handler.handle(
                LoginUserCommand(email="lisa@example.com", password="wrongpass")
            )

    attempts = await token_store.get_failed_attempts("lisa@example.com")
    assert attempts == 3


@pytest.mark.asyncio
async def test_login_blocked_after_5_attempts(user_repo, token_store, token_service):
    await register(user_repo)
    handler = LoginUserHandler(user_repo, token_store, token_service)

    # Заполняем счётчик
    for _ in range(5):
        await token_store.increment_failed_attempts("lisa@example.com", ttl=300)

    with pytest.raises(TooManyAttemptsError):
        await handler.handle(
            LoginUserCommand(email="lisa@example.com", password="password123")
        )


@pytest.mark.asyncio
async def test_login_resets_failed_attempts_on_success(user_repo, token_store, token_service):
    await register(user_repo)
    handler = LoginUserHandler(user_repo, token_store, token_service)

    await token_store.increment_failed_attempts("lisa@example.com", ttl=300)
    await handler.handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )

    attempts = await token_store.get_failed_attempts("lisa@example.com")
    assert attempts == 0