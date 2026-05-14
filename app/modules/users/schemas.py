from pydantic import EmailStr

from app.core.schema import CamelModel


class UserCreate(CamelModel):
    full_name: str
    document_number: str
    document_type: str = "CC"
    email: EmailStr
    phone: str = ""
    role_id: str
    initial_password: str


class UserUpdate(CamelModel):
    full_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    role_id: str | None = None
    is_active: bool | None = None


class UserResponse(CamelModel):
    id: str
    full_name: str
    document_number: str
    email: EmailStr
    phone: str = ""
    role_id: str
    role_name: str
    hierarchy_level: int
    must_change_password: bool
    is_active: bool
