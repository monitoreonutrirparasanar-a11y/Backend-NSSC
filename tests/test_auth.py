from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.datastore import get_store
from app.main import app


def test_admin_login_and_me() -> None:
    get_store.cache_clear()
    with TestClient(app) as client:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"documentNumber": "admin", "password": "admin"},
        )

        assert login_response.status_code == 200
        access_token = login_response.json()["tokens"]["accessToken"]

        me_response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert me_response.status_code == 200
        assert me_response.json()["roleName"] == "Administrador"


def test_admin_can_create_user() -> None:
    get_store.cache_clear()
    with TestClient(app) as client:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"documentNumber": "admin", "password": "admin"},
        )
        access_token = login_response.json()["tokens"]["accessToken"]

        doc = uuid4().hex[:12]
        create_response = client.post(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {access_token}"},
            json={
                "fullName": "Usuario de prueba",
                "documentNumber": doc,
                "documentType": "CC",
                "email": f"prueba-{doc}@nssc.com",
                "phone": "",
                "roleId": "role-prof-zonal",
                "initialPassword": doc,
            },
        )

        assert create_response.status_code == 201
        assert create_response.json()["mustChangePassword"] is True
