import pytest
from app.application.queries.verify_token import VerifyTokenHandler, VerifyTokenQuery
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.domain.exceptions import InvalidTokenError


async def get_tokens(user_repo, token_store, token_service):
    await RegisterUserHandler(user_repo).handle(
        RegisterUserCommand(email="lisa@example.com", password="password123")
    )
    return await LoginUserHandler(user_repo, token_store, token_service).handle(
        LoginUserCommand(email="lisa@example.com", password="password123")
    )


@pytest.mark.asyncio
async def test_verify_valid_token(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = VerifyTokenHandler(token_store, token_service)

    result = await handler.handle(VerifyTokenQuery(access_token=tokens.access_token))

    assert result.email == "lisa@example.com"
    assert result.role  == "user"


@pytest.mark.asyncio
async def test_verify_blacklisted_token_raises(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = VerifyTokenHandler(token_store, token_service)

    # Получаем jti из токена и добавляем в blacklist
    payload = token_service.decode_token(tokens.access_token)
    await token_store.blacklist_token(payload["jti"], ttl=900)

    with pytest.raises(InvalidTokenError, match="revoked"):
        await handler.handle(VerifyTokenQuery(access_token=tokens.access_token))


@pytest.mark.asyncio
async def test_verify_invalid_token_raises(token_store, token_service):
    handler = VerifyTokenHandler(token_store, token_service)

    with pytest.raises(InvalidTokenError):
        await handler.handle(VerifyTokenQuery(access_token="invalid.token.here"))


@pytest.mark.asyncio
async def test_verify_refresh_token_as_access_raises(user_repo, token_store, token_service):
    tokens  = await get_tokens(user_repo, token_store, token_service)
    handler = VerifyTokenHandler(token_store, token_service)

    with pytest.raises(InvalidTokenError, match="Not an access token"):
        await handler.handle(VerifyTokenQuery(access_token=tokens.refresh_token))