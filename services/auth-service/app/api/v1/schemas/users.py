from uuid import UUID

from pydantic import BaseModel


class ChangeRoleRequest(BaseModel):
    role: str


class UserSummaryResponse(BaseModel):
    id:          UUID
    email:       str
    role:        str
    is_active:   bool
    is_verified: bool
    full_name:   str | None
