from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.v1.schemas.profile import ProfileResponse
from app.api.v1.schemas.users import ChangeRoleRequest, UserSummaryResponse
from app.application.commands.change_user_role import (
    ChangeUserRoleCommand,
    ChangeUserRoleHandler,
)
from app.application.queries.get_user_profile import GetUserProfileHandler, GetUserProfileQuery
from app.application.queries.list_users import ListUsersHandler, ListUsersQuery
from app.core.dependencies import (
    get_change_role_handler,
    get_list_users_handler,
    get_profile_handler,
    require_admin,
)
from app.domain.exceptions import InvalidRoleError, UserNotFoundError

router = APIRouter(prefix="/auth/users", tags=["Users"])


@router.get(
    "",
    response_model=list[UserSummaryResponse],
    dependencies=[Depends(require_admin)],
)
async def list_users(
    actor_id: UUID                = Depends(require_admin),
    handler:  ListUsersHandler    = Depends(get_list_users_handler),
):
    """Список всех пользователей — только для администратора"""
    dtos = await handler.handle(ListUsersQuery(actor_id=actor_id))
    return [UserSummaryResponse(**dto.__dict__) for dto in dtos]


@router.patch(
    "/{user_id}/role",
    response_model=ProfileResponse,
)
async def change_user_role(
    user_id:  UUID,
    body:     ChangeRoleRequest,
    actor_id: UUID                    = Depends(require_admin),
    handler:  ChangeUserRoleHandler   = Depends(get_change_role_handler),
    profile_handler: GetUserProfileHandler = Depends(get_profile_handler),
):
    """Назначить роль пользователю (user / analyst / admin)"""
    try:
        await handler.handle(ChangeUserRoleCommand(
            actor_id=actor_id,
            user_id=user_id,
            new_role=body.role,
        ))
        dto = await profile_handler.handle(GetUserProfileQuery(user_id=user_id))
        return ProfileResponse(**dto.__dict__)
    except InvalidRoleError as e:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(e))
    except UserNotFoundError as e:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(e))
    except ValueError as e:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))
