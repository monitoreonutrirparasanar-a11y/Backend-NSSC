from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import CurrentUserDependency, StoreDependency, require_permissions
from app.modules.roles.schemas import RoleCreate, RoleResponse, RoleUpdate, serialize_role

router = APIRouter(prefix="/roles", tags=["roles"])


@router.get("", response_model=list[RoleResponse])
def list_roles(store: StoreDependency, _: CurrentUserDependency):
    roles = sorted(store.list("roles"), key=lambda role: role["hierarchy_level"])
    return [serialize_role(role) for role in roles]


@router.post(
    "",
    response_model=RoleResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions("roles:manage"))],
)
def create_role(payload: RoleCreate, store: StoreDependency):
    if store.find_one("roles", "code", payload.code):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe un rol con ese código.")

    role = store.create("roles", payload.model_dump())
    return serialize_role(role)


@router.patch(
    "/{role_id}",
    response_model=RoleResponse,
    dependencies=[Depends(require_permissions("roles:manage"))],
)
def update_role(role_id: str, payload: RoleUpdate, store: StoreDependency):
    role = store.get("roles", role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado.")

    updated_role = store.update(
        "roles",
        role_id,
        payload.model_dump(exclude_none=True),
    )
    return serialize_role(updated_role)


@router.delete(
    "/{role_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_permissions("roles:manage"))],
)
def delete_role(role_id: str, store: StoreDependency):
    if not store.get("roles", role_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado.")

    for user in store.list("users"):
        if user.get("role_id") == role_id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No se puede eliminar el rol porque hay usuarios asignados.",
            )

    try:
        store.delete("roles", role_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado.") from None
    return None
