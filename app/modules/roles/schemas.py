from typing import Any

from pydantic import Field

from app.core.schema import CamelModel


class RoleBase(CamelModel):
    name: str
    code: str
    hierarchy_level: int = Field(ge=1)
    description: str
    permissions: list[str] = []
    is_active: bool = True


class RoleCreate(RoleBase):
    pass


class RoleUpdate(CamelModel):
    name: str | None = None
    code: str | None = None
    hierarchy_level: int | None = Field(default=None, ge=1)
    description: str | None = None
    permissions: list[str] | None = None
    is_active: bool | None = None


class RoleResponse(RoleBase):
    id: str


def serialize_role(role: dict[str, Any]) -> RoleResponse:
    return RoleResponse.model_validate(role)
