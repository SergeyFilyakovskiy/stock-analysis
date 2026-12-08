from collections.abc import AsyncGenerator, Callable
from uuid import UUID

from fastapi import Depends, Header, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.domain.entities import CurrentUser
from app.domain.exceptions import AccessDeniedError
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.db.repositories.role_repo import RoleRepository
from app.infrastructure.db.session import get_session


async def get_db_session() -> AsyncGenerator[AsyncSession, None]:
    async for session in get_session():
        yield session


def get_repository(session: AsyncSession = Depends(get_db_session)) -> ForecastRepository:
    return ForecastRepository(session)


async def get_current_user(
    x_user_id: str | None = Header(default=None),
    x_user_role: str | None = Header(default=None),
    session: AsyncSession = Depends(get_db_session),
) -> CurrentUser:
    if not x_user_id or not x_user_role:
        raise HTTPException(status_code=401, detail="Missing user identity headers")
    try:
        user_id = UUID(x_user_id)
    except ValueError as error:
        raise HTTPException(status_code=401, detail="Invalid X-User-Id format") from error
    if x_user_role not in {"user", "admin", "analyst"}:
        raise HTTPException(status_code=401, detail="Invalid X-User-Role header")
    override = await RoleRepository(session).get_role(user_id)
    return CurrentUser(user_id=user_id, role=override or x_user_role)


def require_roles(*roles: str) -> Callable:
    async def dependency(user: CurrentUser = Depends(get_current_user)) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(status_code=403, detail="Insufficient permissions")
        return user
    return dependency


def ensure_owner(owner_id: UUID, user: CurrentUser) -> None:
    if user.role != "admin" and owner_id != user.user_id:
        raise AccessDeniedError("Access denied")
