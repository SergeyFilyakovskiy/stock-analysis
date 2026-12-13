from uuid import UUID

from fastapi import APIRouter, Depends, status

from app.api.v1.schemas.forecast import RoleSchema, RoleUpdateSchema
from app.core.dependencies import get_current_user, get_db_session, require_roles
from app.domain.entities import CurrentUser
from app.infrastructure.db.repositories.role_repo import RoleRepository


router = APIRouter(prefix="/roles", tags=["forecast roles"])


@router.get("/me", response_model=RoleSchema)
async def get_my_role(user: CurrentUser = Depends(get_current_user)) -> RoleSchema:
    return RoleSchema(user_id=user.user_id, role=user.role)


@router.get("", response_model=list[RoleSchema])
async def list_roles(
    user: CurrentUser = Depends(require_roles("admin")),
    session=Depends(get_db_session),
) -> list[RoleSchema]:
    rows = await RoleRepository(session).list_roles()
    return [RoleSchema(user_id=row.user_id, role=row.role) for row in rows]


@router.put("/{user_id}", response_model=RoleSchema)
async def set_role(
    user_id: UUID,
    payload: RoleUpdateSchema,
    user: CurrentUser = Depends(require_roles("admin")),
    session=Depends(get_db_session),
) -> RoleSchema:
    role = await RoleRepository(session).set_role(user_id, payload.role)
    return RoleSchema(user_id=role.user_id, role=role.role)


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def reset_role(
    user_id: UUID,
    user: CurrentUser = Depends(require_roles("admin")),
    session=Depends(get_db_session),
) -> None:
    await RoleRepository(session).delete_role(user_id)
