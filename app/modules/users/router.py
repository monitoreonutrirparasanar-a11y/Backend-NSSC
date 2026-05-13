from fastapi import APIRouter, Depends, HTTPException, status

from app.core.dependencies import CurrentUserDependency, StoreDependency, get_role_or_404, require_permissions
from app.core.security import hash_password
from app.modules.users.schemas import UserCreate, UserResponse, UserUpdate

router = APIRouter(prefix="/users", tags=["users"])


def serialize_user_response(user: dict, role: dict) -> UserResponse:
    return UserResponse(
        id=user["id"],
        full_name=user["full_name"],
        document_number=user["document_number"],
        email=user["email"],
        role_name=role["name"],
        hierarchy_level=role["hierarchy_level"],
        must_change_password=user["must_change_password"],
        is_active=user["is_active"],
    )


@router.get("", response_model=list[UserResponse], dependencies=[Depends(require_permissions("users:manage"))])
def list_users(store: StoreDependency):
    users = []
    for user in store.list("users"):
        role = get_role_or_404(store, user["role_id"])
        users.append(serialize_user_response(user, role))
    return users


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_permissions("users:manage"))],
)
def create_user(payload: UserCreate, store: StoreDependency):
    if store.find_one("users", "document_number", payload.document_number):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Ya existe un usuario con ese documento.",
        )

    role = get_role_or_404(store, payload.role_id)
    user = store.create(
        "users",
        {
            "full_name": payload.full_name,
            "document_type": payload.document_type,
            "document_number": payload.document_number,
            "email": str(payload.email),
            "phone": payload.phone,
            "role_id": payload.role_id,
            "password_hash": hash_password(payload.initial_password),
            "must_change_password": True,
            "is_active": True,
        },
    )
    return serialize_user_response(user, role)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    dependencies=[Depends(require_permissions("users:manage"))],
)
def update_user(user_id: str, payload: UserUpdate, store: StoreDependency, _: CurrentUserDependency):
    user = store.get("users", user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")

    updated_user = store.update("users", user_id, payload.model_dump(exclude_none=True))
    role = get_role_or_404(store, updated_user["role_id"])
    return serialize_user_response(updated_user, role)
