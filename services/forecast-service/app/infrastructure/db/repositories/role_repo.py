from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.infrastructure.db.models import ForecastUserRoleModel


class RoleRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_role(self, user_id: UUID) -> str | None:
        result = await self.session.execute(
            select(ForecastUserRoleModel.role).where(ForecastUserRoleModel.user_id == user_id)
        )
        return result.scalar_one_or_none()

    async def list_roles(self) -> list[ForecastUserRoleModel]:
        result = await self.session.execute(
            select(ForecastUserRoleModel).order_by(ForecastUserRoleModel.updated_at.desc())
        )
        return list(result.scalars().all())

    async def set_role(self, user_id: UUID, role: str) -> ForecastUserRoleModel:
        model = await self.session.get(ForecastUserRoleModel, user_id)
        if model is None:
            model = ForecastUserRoleModel(user_id=user_id, role=role)
            self.session.add(model)
        else:
            model.role = role
        await self.session.flush()
        return model

    async def delete_role(self, user_id: UUID) -> None:
        model = await self.session.get(ForecastUserRoleModel, user_id)
        if model is not None:
            await self.session.delete(model)
            await self.session.flush()
