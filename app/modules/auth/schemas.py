from app.core.schema import CamelModel
from app.modules.users.schemas import UserResponse


class LoginRequest(CamelModel):
    document_number: str
    password: str


class ChangePasswordRequest(CamelModel):
    current_password: str
    new_password: str


class RefreshRequest(CamelModel):
    refresh_token: str


class TokenPair(CamelModel):
    access_token: str
    refresh_token: str


class MeResponse(UserResponse):
    permissions: list[str]


class LoginResponse(CamelModel):
    """Mismo usuario que `/auth/me` (incluye permisos del rol) para que el cliente no falle al armar la sesión."""
    user: MeResponse
    tokens: TokenPair
