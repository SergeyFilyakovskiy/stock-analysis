from __future__ import annotations

from uuid import UUID

import jwt as pyjwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.domain.entities import CurrentUser
from app.domain.exceptions import AccessDeniedError
from app.infrastructure.db.repositories.forecast_repo import ForecastRepository
from app.infrastructure.db.repositories.role_repo import RoleRepository
from app.infrastructure.db.session import AsyncSessionFactory


bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_ROLES = {"user", "analyst", "admin"}


# ── Инфраструктурные зависимости ──────────────────────────

async def get_db_session() -> AsyncSession:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def get_repository(
    session: AsyncSession = Depends(get_db_session),
) -> ForecastRepository:
    return ForecastRepository(session)


# ── Аутентификация / авторизация ───────────────────────────

def _decode_token(access_token: str) -> dict:
    """Проверяет подпись и срок JWT тем же секретом, что auth-service.

    Blacklist JTI проверяется Traefik forwardAuth (/api/v1/verify) до запроса.
    """
    try:
        payload = pyjwt.decode(
            access_token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except pyjwt.InvalidTokenError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    if payload.get("type") != "access":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token type")
    return payload


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    session: AsyncSession = Depends(get_db_session),
) -> CurrentUser:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )
    payload = _decode_token(credentials.credentials)
    try:
        user_id = UUID(payload["sub"])
    except (KeyError, ValueError):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token subject")

    # Локальное переопределение роли (DEC-01=B), иначе роль из JWT auth-service
    role = await RoleRepository(session).get_role(user_id) or payload.get("role", "")
    if role not in ALLOWED_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"Unknown role: {role}")
    return CurrentUser(user_id=user_id, role=role)


def require_roles(*roles: str):
    """Фабрика зависимостей: пропускает только перечисленные роли."""

    async def dependency(
        user: CurrentUser = Depends(get_current_user),
    ) -> CurrentUser:
        if user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {' or '.join(roles)}",
            )
        return user

    return dependency


def ensure_owner(owner_id: UUID, user: CurrentUser) -> None:
    """Доступ к чужим ресурсам запрещён всем, кроме admin."""
    if user.role != "admin" and owner_id != user.user_id:
        raise AccessDeniedError("Access to another user's resource is denied")
