# app/core/dependencies.py
from __future__ import annotations

from uuid import UUID

import jwt as pyjwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.infrastructure.db.session import AsyncSessionFactory

bearer_scheme = HTTPBearer(auto_error=False)

ALLOWED_ROLES = {"user", "analyst", "admin"}

# Иерархия прав: роль включает себя и все роли ниже
ROLE_HIERARCHY = {
    "user":    {"user"},
    "analyst": {"analyst", "user"},
    "admin":   {"admin", "analyst", "user"},
}


# ── Инфраструктурные зависимости ──────────────────────────

async def get_session() -> AsyncSession:
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ── Аутентификация / авторизация ───────────────────────────

def _decode_role(access_token: str) -> tuple[UUID, str]:
    """Проверяет JWT (подпись тем же секретом, что auth-service) и возвращает (user_id, role)"""
    try:
        payload = pyjwt.decode(
            access_token,
            settings.jwt_secret.get_secret_value(),
            algorithms=[settings.jwt_algorithm],
        )
    except pyjwt.ExpiredSignatureError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except pyjwt.JWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid token")

    role = payload.get("role", "")
    if role not in ALLOWED_ROLES:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=f"Unknown role: {role}")
    return UUID(payload["sub"]), role


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> tuple[UUID, str]:
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authorization header missing",
        )
    return _decode_role(credentials.credentials)


def _role_dependency(required: str):
    """
    Фабрика зависимостей: проверяет роль по JWT.
    Возвращает user_id (UUID) прошедшего проверку пользователя.
    """

    async def dependency(
        current: tuple[UUID, str] = Depends(get_current_user),
    ) -> UUID:
        user_id, role = current
        if required not in ROLE_HIERARCHY.get(role, set()):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Requires role: {required}",
            )
        return user_id

    return dependency


require_user    = _role_dependency("user")
require_analyst = _role_dependency("analyst")
require_admin   = _role_dependency("admin")
