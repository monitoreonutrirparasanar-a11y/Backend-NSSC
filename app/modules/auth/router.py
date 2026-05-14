from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUserDependency, StoreDependency, get_role_or_404
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)
from app.modules.auth.schemas import (
    ChangePasswordRequest,
    LoginRequest,
    LoginResponse,
    MeResponse,
    RefreshRequest,
    TokenPair,
)
from app.modules.users.schemas import UserResponse

router = APIRouter(prefix="/auth", tags=["auth"])


def serialize_user_response(user: dict, role: dict) -> UserResponse:
    return UserResponse(
        id=user["id"],
        full_name=user["full_name"],
        document_number=user["document_number"],
        email=user["email"],
        phone=user.get("phone", "") or "",
        role_id=user["role_id"],
        role_name=role["name"],
        hierarchy_level=role["hierarchy_level"],
        must_change_password=user["must_change_password"],
        is_active=user["is_active"],
    )


@router.post("/login", response_model=LoginResponse)
def login(payload: LoginRequest, store: StoreDependency):
    user = store.find_one("users", "document_number", payload.document_number)
    if not user or not verify_password(payload.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Credenciales inválidas.")

    role = get_role_or_404(store, user["role_id"])
    base_user = serialize_user_response(user, role)
    return LoginResponse(
        user=MeResponse(
            **base_user.model_dump(),
            permissions=list(role.get("permissions") or []),
        ),
        tokens=TokenPair(
            access_token=create_access_token(user["id"]),
            refresh_token=create_refresh_token(user["id"]),
        ),
    )


@router.post("/refresh", response_model=TokenPair)
def refresh_token(payload: RefreshRequest):
    try:
        token_payload = decode_token(payload.refresh_token)
    except ValueError as error:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(error)) from error

    if token_payload.get("type") != "refresh" or not token_payload.get("sub"):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token inválido.")

    user_id = token_payload["sub"]
    return TokenPair(
        access_token=create_access_token(user_id),
        refresh_token=create_refresh_token(user_id),
    )


@router.get("/me", response_model=MeResponse)
def me(current_user: CurrentUserDependency):
    role = current_user["role"]
    return MeResponse(
        id=current_user["id"],
        full_name=current_user["full_name"],
        document_number=current_user["document_number"],
        email=current_user["email"],
        phone=current_user.get("phone", "") or "",
        role_id=current_user["role_id"],
        role_name=role["name"],
        hierarchy_level=role["hierarchy_level"],
        must_change_password=current_user["must_change_password"],
        is_active=current_user["is_active"],
        permissions=role["permissions"],
    )


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    current_user: CurrentUserDependency,
    store: StoreDependency,
):
    if not verify_password(payload.current_password, current_user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="La contraseña actual no es correcta.",
        )

    store.update(
        "users",
        current_user["id"],
        {
            "password_hash": hash_password(payload.new_password),
            "must_change_password": False,
        },
    )
    return {"success": True}
