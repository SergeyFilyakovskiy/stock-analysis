from __future__ import annotations

from uuid import UUID

from app.domain.entities import OAuthAccount, User, UserProfile
from app.domain.interfaces.i_user_repo import IUserRepo


class FakeUserRepo(IUserRepo):
    """In-memory репозиторий — не нужна БД для unit-тестов"""

    def __init__(self) -> None:
        self._users:         dict[UUID, User]         = {}
        self._oauth_accounts: list[OAuthAccount]      = []

    async def save(self, user: User) -> None:
        self._users[user.id] = user

    async def get_by_id(self, user_id: UUID) -> User | None:
        for user in self._users.values():
            if user.id == user_id:
                return user
        return None


    async def get_by_email(self, email: str) -> User | None:
        return next(
            (u for u in self._users.values() if u.email.value == email.lower()),
            None,
        )

    async def delete(self, user_id: UUID) -> None:
        user = self._users.get(user_id)
        if user:
            user.is_active = False

    async def exists_by_email(self, email: str) -> bool:
        return any(u.email.value == email.lower() for u in self._users.values())

    async def list_all(self) -> list[User]:
        return list(self._users.values())

    async def get_profile(self, user_id: UUID) -> UserProfile | None:
        user = self._users.get(user_id)
        return user.profile if user else None

    async def update_profile(self, user_id: UUID, profile: UserProfile) -> None:
        user = self._users.get(user_id)
        if user:
            user.profile = profile

    async def save_oauth_account(self, account: OAuthAccount) -> None:
        self._oauth_accounts.append(account)

    async def get_oauth_account(
        self,
        provider: str,
        provider_user_id: str,
    ) -> OAuthAccount | None:
        return next(
            (a for a in self._oauth_accounts
             if a.provider == provider and a.provider_user_id == provider_user_id),
            None,
        )

    async def get_oauth_accounts_by_user(self, user_id: UUID) -> list[OAuthAccount]:
        return [a for a in self._oauth_accounts if a.user_id == user_id]

    async def delete_oauth_account(self, provider: str, user_id: UUID) -> None:
        self._oauth_accounts = [
            a for a in self._oauth_accounts
            if not (a.provider == provider and a.user_id == user_id)
        ]