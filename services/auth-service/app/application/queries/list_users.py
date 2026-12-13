from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.exceptions import InvalidRoleError
from app.domain.interfaces.i_user_repo import IUserRepo


@dataclass
class ListUsersQuery:
    actor_id: UUID


@dataclass
class UserSummaryDTO:
    id:          UUID
    email:       str
    role:        str
    is_active:   bool
    is_verified: bool
    full_name:   str | None


class ListUsersHandler:
    """Список пользователей — только для администратора"""

    def __init__(self, user_repo: IUserRepo) -> None:
        self.user_repo = user_repo

    async def handle(self, query: ListUsersQuery) -> list[UserSummaryDTO]:

        actor = await self.user_repo.get_by_id(query.actor_id)
        if not actor or not actor.is_admin():
            raise InvalidRoleError("Only admin can list users")

        users = await self.user_repo.list_all()
        return [
            UserSummaryDTO(
                id=user.id,
                email=user.email.value,
                role=user.role.value,
                is_active=user.is_active,
                is_verified=user.is_verified,
                full_name=user.profile.full_name,
            )
            for user in users
        ]
