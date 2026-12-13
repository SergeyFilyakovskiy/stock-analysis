import pytest
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.domain.exceptions import UserAlreadyExistsError


@pytest.mark.asyncio
async def test_register_creates_user(user_repo):
    handler = RegisterUserHandler(user_repo)
    command = RegisterUserCommand(
        email="lisa@example.com",
        password="password123",
        first_name="Lisa",
    )
    user = await handler.handle(command)

    assert user.email.value == "lisa@example.com"
    assert user.profile.first_name == "Lisa"
    assert user.is_active is True
    assert user.is_verified is False


@pytest.mark.asyncio
async def test_register_duplicate_email_raises(user_repo):
    handler = RegisterUserHandler(user_repo)
    command = RegisterUserCommand(email="lisa@example.com", password="password123")

    await handler.handle(command)

    with pytest.raises(UserAlreadyExistsError):
        await handler.handle(command)


@pytest.mark.asyncio
async def test_register_weak_password_raises(user_repo):
    handler = RegisterUserHandler(user_repo)
    command = RegisterUserCommand(email="lisa@example.com", password="short")

    with pytest.raises(ValueError):
        await handler.handle(command)


@pytest.mark.asyncio
async def test_register_invalid_email_raises(user_repo):
    handler = RegisterUserHandler(user_repo)
    command = RegisterUserCommand(email="not-an-email", password="password123")

    with pytest.raises(ValueError):
        await handler.handle(command)