from uuid import UUID
from pydantic import BaseModel, Field


class ProfileResponse(BaseModel):
    id:          UUID
    email:       str
    role:        str
    first_name:  str | None
    last_name:   str | None
    bio:         str | None
    avatar_url:  str | None
    is_verified: bool
    full_name:   str | None


class UpdateProfileRequest(BaseModel):
    first_name: str | None = Field(default=None, max_length=100)
    last_name:  str | None = Field(default=None, max_length=100)
    bio:        str | None = Field(default=None, max_length=2048)
    avatar_url: str | None = Field(default=None, max_length=500)


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password:     str = Field(min_length=8, max_length=128)