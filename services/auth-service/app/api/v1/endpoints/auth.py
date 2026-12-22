from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.schemas.auth import (
    LoginRequest,
    RefreshRequest,
    RegisterRequest,
    TokenResponse,
)
from app.api.v1.schemas.profile import (
    ChangePasswordRequest,
    ProfileResponse,
    UpdateProfileRequest,
)
from app.application.commands.change_password import ChangePasswordCommand, ChangePasswordHandler
from app.application.commands.login_user import LoginUserCommand, LoginUserHandler
from app.application.commands.logout_user import LogoutUserCommand, LogoutUserHandler
from app.application.commands.refresh_token import RefreshTokenCommand, RefreshTokenHandler
from app.application.commands.register_user import RegisterUserCommand, RegisterUserHandler
from app.application.commands.update_profile import UpdateProfileCommand, UpdateProfileHandler
from app.application.queries.get_user_profile import GetUserProfileHandler, GetUserProfileQuery
from app.application.queries.verify_token import VerifyTokenHandler, VerifyTokenQuery
from app.application.services.token_service import TokenService
from app.core.dependencies import (
    get_access_token,
    get_change_password_handler,
    get_login_handler,
    get_logout_handler,
    get_profile_handler,
    get_refresh_handler,
    get_register_handler,
    get_update_profile_handler,
    get_verify_handler,
)
from app.domain.exceptions import (
    InvalidCredentialsError,
    InvalidTokenError,
    TooManyAttemptsError,
    UserAlreadyExistsError,
    UserInactiveError,
    UserNotFoundError,
)

router = APIRouter(prefix="/auth", tags=["Auth"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(
    body:          RegisterRequest,
    handler:       RegisterUserHandler = Depends(get_register_handler),
    login_handler: LoginUserHandler    = Depends(get_login_handler),
):
    try:
        await handler.handle(RegisterUserCommand(
            email=body.email,
            password=body.password,
            first_name=body.first_name,
            last_name=body.last_name,
        ))
        tokens = await login_handler.handle(
            LoginUserCommand(email=body.email, password=body.password)
        )
        return TokenResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
        )
    except UserAlreadyExistsError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(e))
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.post("/login", response_model=TokenResponse)
async def login(
    body:    LoginRequest,
    handler: LoginUserHandler = Depends(get_login_handler),
):
    try:
        tokens = await handler.handle(
            LoginUserCommand(email=body.email, password=body.password)
        )
        return TokenResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
        )
    except InvalidCredentialsError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    except TooManyAttemptsError:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, detail="Too many attempts, try later")
    except UserInactiveError:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Account is deactivated")


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    body:    RefreshRequest,
    handler: RefreshTokenHandler = Depends(get_refresh_handler),
):
    try:
        tokens = await handler.handle(
            RefreshTokenCommand(refresh_token=body.refresh_token)
        )
        return TokenResponse(
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
        )
    except InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    access_token: str               = Depends(get_access_token),
    handler:      LogoutUserHandler = Depends(get_logout_handler),
):
    try:
        payload = TokenService().decode_token(access_token)
        await handler.handle(LogoutUserCommand(
            access_token=access_token,
            user_id=UUID(payload["sub"]),
        ))
    except InvalidTokenError:
        pass


@router.get("/me", response_model=ProfileResponse)
async def get_me(
    access_token:    str                  = Depends(get_access_token),
    verify_handler:  VerifyTokenHandler   = Depends(get_verify_handler),
    profile_handler: GetUserProfileHandler = Depends(get_profile_handler),
):
    try:
        verified = await verify_handler.handle(
            VerifyTokenQuery(access_token=access_token)
        )
        dto = await profile_handler.handle(
            GetUserProfileQuery(user_id=verified.user_id)
        )
        return ProfileResponse(**dto.__dict__)
    except InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(e))


@router.patch("/me/profile", response_model=ProfileResponse)
async def update_me_profile(
    body:            UpdateProfileRequest,
    access_token:    str                   = Depends(get_access_token),
    verify_handler:  VerifyTokenHandler    = Depends(get_verify_handler),
    update_handler:  UpdateProfileHandler  = Depends(get_update_profile_handler),
    profile_handler: GetUserProfileHandler = Depends(get_profile_handler),
):
    """Личный кабинет: обновление имени, bio и аватара."""
    try:
        verified = await verify_handler.handle(
            VerifyTokenQuery(access_token=access_token)
        )
        await update_handler.handle(UpdateProfileCommand(
            user_id=verified.user_id,
            first_name=body.first_name,
            last_name=body.last_name,
            bio=body.bio,
            avatar_url=body.avatar_url,
        ))
        dto = await profile_handler.handle(
            GetUserProfileQuery(user_id=verified.user_id)
        )
        return ProfileResponse(**dto.__dict__)
    except InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except UserNotFoundError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))


@router.post("/me/password", status_code=status.HTTP_204_NO_CONTENT)
async def change_me_password(
    body:            ChangePasswordRequest,
    access_token:    str                   = Depends(get_access_token),
    verify_handler:  VerifyTokenHandler    = Depends(get_verify_handler),
    change_handler:  ChangePasswordHandler = Depends(get_change_password_handler),
):
    """Личный кабинет: смена пароля с проверкой текущего."""
    try:
        verified = await verify_handler.handle(
            VerifyTokenQuery(access_token=access_token)
        )
        await change_handler.handle(ChangePasswordCommand(
            user_id=verified.user_id,
            current_password=body.current_password,
            new_password=body.new_password,
        ))
    except InvalidTokenError as e:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except InvalidCredentialsError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(e))
    except UserNotFoundError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))