from dataclasses import dataclass
from uuid import UUID

from app.domain.exceptions import InvalidCredentialsError, UserNotFoundError
from app.domain.interfaces.i_user_repo import IUserRepo
from app.domain.value_objects import HashedPassword


@dataclass(frozen=True)
class ChangePasswordCommand:
    user_id: UUID
    current_password: str
    new_password: str


class ChangePasswordHandler:
    """Смена пароля с проверкой текущего; для OAuth-only аккаунтов запрещена."""

    def __init__(self, user_repo: IUserRepo) -> None:
        self.user_repo = user_repo

    async def handle(self, command: ChangePasswordCommand) -> None:
        user = await self.user_repo.get_by_id(command.user_id)
        if not user:
            raise UserNotFoundError(f"User {command.user_id} not found")
        if user.hashed_password is None:
            raise InvalidCredentialsError("Account has no password (OAuth-only)")
        if not user.verify_password(command.current_password):
            raise InvalidCredentialsError("Current password is incorrect")

        user.hashed_password = HashedPassword.from_plain(command.new_password)
        await self.user_repo.save(user)
