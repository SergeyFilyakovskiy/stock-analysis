from dataclasses import dataclass
from uuid import UUID

from app.domain.exceptions import UserNotFoundError
from app.domain.interfaces.i_user_repo import IUserRepo


@dataclass(frozen=True)
class UpdateProfileCommand:
    user_id: UUID
    first_name: str | None
    last_name: str | None
    bio: str | None
    avatar_url: str | None


class UpdateProfileHandler:
    """Обновление профиля текущего пользователя (личный кабинет)."""

    def __init__(self, user_repo: IUserRepo) -> None:
        self.user_repo = user_repo

    async def handle(self, command: UpdateProfileCommand) -> None:
        user = await self.user_repo.get_by_id(command.user_id)
        if not user:
            raise UserNotFoundError(f"User {command.user_id} not found")

        user.update_profile(
            first_name=command.first_name,
            last_name=command.last_name,
            bio=command.bio,
            avatar_url=command.avatar_url,
        )
        await self.user_repo.update_profile(command.user_id, user.profile)
