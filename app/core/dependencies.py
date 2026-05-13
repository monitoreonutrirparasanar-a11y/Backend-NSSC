from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer

from app.core.datastore import FirestoreStore, InMemoryStore, get_store
from app.core.security import decode_token

StoreDependency = Annotated[InMemoryStore | FirestoreStore, Depends(get_store)]
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login")
TokenDependency = Annotated[str, Depends(oauth2_scheme)]


def get_role_or_404(store: InMemoryStore | FirestoreStore, role_id: str) -> dict:
    role = store.get("roles", role_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rol no encontrado.")
    return role


def serialize_user(user: dict, role: dict) -> dict:
    return {
        "id": user["id"],
        "full_name": user["full_name"],
        "document_number": user["document_number"],
        "email": user["email"],
        "role_name": role["name"],
        "hierarchy_level": role["hierarchy_level"],
        "permissions": role["permissions"],
        "must_change_password": user["must_change_password"],
    }


def get_current_user(token: TokenDependency, store: StoreDependency) -> dict:
    try:
        payload = decode_token(token)
    except ValueError as error:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error),
            headers={"WWW-Authenticate": "Bearer"},
        ) from error

    user_id = payload.get("sub")
    token_type = payload.get("type")
    if not user_id or token_type != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token de acceso inválido.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = store.get("users", user_id)
    if not user or not user["is_active"]:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no disponible.")

    role = get_role_or_404(store, user["role_id"])
    return user | {"role": role}


CurrentUserDependency = Annotated[dict, Depends(get_current_user)]


def require_permissions(*permissions: str):
    def dependency(current_user: CurrentUserDependency) -> dict:
        current_permissions = set(current_user["role"]["permissions"])
        if not set(permissions).issubset(current_permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para ejecutar esta acción.",
            )
        return current_user

    return dependency
