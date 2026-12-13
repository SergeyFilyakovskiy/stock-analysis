from __future__ import annotations

from uuid import UUID

from app.domain.interfaces.i_token_store import ITokenStore


class FakeTokenStore(ITokenStore):
    """In-memory token store"""

    def __init__(self) -> None:
        self._refresh_tokens:  dict[str, str] = {}  # user_id → token
        self._blacklist:       set[str]        = set()
        self._failed_attempts: dict[str, int]  = {}

    async def save_refresh_token(self, user_id: UUID, token: str, ttl: int) -> None:
        self._refresh_tokens[str(user_id)] = token

    async def get_refresh_token(self, user_id: UUID) -> str | None:
        return self._refresh_tokens.get(str(user_id))

    async def delete_refresh_token(self, user_id: UUID) -> None:
        self._refresh_tokens.pop(str(user_id), None)

    async def refresh_token_exists(self, user_id: UUID, token: str) -> bool:
        return self._refresh_tokens.get(str(user_id)) == token

    async def blacklist_token(self, jti: str, ttl: int) -> None:
        self._blacklist.add(jti)

    async def is_blacklisted(self, jti: str) -> bool:
        return jti in self._blacklist

    async def increment_failed_attempts(self, email: str, ttl: int) -> int:
        self._failed_attempts[email] = self._failed_attempts.get(email, 0) + 1
        return self._failed_attempts[email]

    async def get_failed_attempts(self, email: str) -> int:
        return self._failed_attempts.get(email, 0)

    async def reset_failed_attempts(self, email: str) -> None:
        self._failed_attempts.pop(email, None)