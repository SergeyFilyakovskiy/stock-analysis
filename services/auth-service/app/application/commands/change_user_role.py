from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from app.domain.entities import User
from app.domain.exceptions import InvalidRoleError, UserNotFoundError
from app.domain.interfaces.i_user_repo import IUserRepo
from app.domain.value_objects import Role


@dataclass
class ChangeUserRoleCommand:
    actor_id:  UUID
    user_id:   UUID
    new_role:  str


class ChangeUserRoleHandler:

    def __init__(self, user_repo: IUserRepo) -> None:
        self.user_repo = user_repo

    async def handle(self, command: ChangeUserRoleCommand) -> User:

        # 1. Актор обязан существовать и быть админом
        actor = await self.user_repo.get_by_id(command.actor_id)
        if not actor or not actor.is_admin():
            raise InvalidRoleError("Only admin can change user roles")

        # 2. Валидация новой роли через value object
        role_vo = Role(command.new_role)

        # 3. Ищем целевого пользователя
        user = await self.user_repo.get_by_id(command.user_id)
        if not user:
            raise UserNotFoundError(f"User {command.user_id} not found")

        # 4. Защита от понижения последнего администратора
        if user.is_admin() and not role_vo.is_admin():
            admins = [u for u in await self.user_repo.list_all() if u.is_admin()]
            if len(admins) <= 1:
                raise InvalidRoleError("Cannot demote the last admin")

        # 5. Применяем роль
        object.__setattr__(user, 'role', role_vo)
        await self.user_repo.save(user)

        return user
