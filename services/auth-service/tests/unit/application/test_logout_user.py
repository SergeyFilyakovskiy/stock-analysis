import pytest
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.application.commands.logout_user import LogoutUserCommand, LogoutUserHandler
from app.application.queries.verify_token import VerifyTokenHandler, VerifyTokenQuery
from app.domain.exceptions import InvalidTokenError
from uuid import UUID


async def get_tokens(user_repo, token_store, token_service):
    await RegisterUserHandler(user_repo).handle(
        RegisterUserCommand(email="lisa@example.com", password="password123")
    )
    return await LoginUserHandler(user_repo, token_store, token_service).handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )


@pytest.mark.asyncio
async def test_logout_blacklists_access_token(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = LogoutUserHandler(token_store, token_service)

    payload = token_service.decode_token(tokens.access_token)
    await handler.handle(LogoutUserCommand(
        access_token=tokens.access_token,
        user_id=UUID(payload["sub"]),
    ))

    assert await token_store.is_blacklisted(payload["jti"]) is True


@pytest.mark.asyncio
async def test_logout_removes_refresh_token(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = LogoutUserHandler(token_store, token_service)

    payload = token_service.decode_token(tokens.access_token)
    user_id = UUID(payload["sub"])

    await handler.handle(LogoutUserCommand(
        access_token=tokens.access_token,
        user_id=user_id,
    ))

    stored = await token_store.get_refresh_token(user_id)
    assert stored is None


@pytest.mark.asyncio
async def test_logout_token_rejected_by_verify(user_repo, token_store, token_service):
    tokens         = await get_tokens(user_repo, token_store, token_service)
    logout_handler = LogoutUserHandler(token_store, token_service)
    verify_handler = VerifyTokenHandler(token_store, token_service)

    payload = token_service.decode_token(tokens.access_token)
    await logout_handler.handle(LogoutUserCommand(
        access_token=tokens.access_token,
        user_id=UUID(payload["sub"]),
    ))

    with pytest.raises(InvalidTokenError, match="revoked"):
        await verify_handler.handle(VerifyTokenQuery(access_token=tokens.access_token))