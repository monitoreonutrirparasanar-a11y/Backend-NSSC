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
        body = login_response.json()
        access_token = body["tokens"]["accessToken"]
        assert "permissions" in body["user"]
        assert isinstance(body["user"]["permissions"], list)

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
        assert create_response.json()["mustChangePassword"] is False


def test_admin_cannot_delete_self() -> None:
    get_store.cache_clear()
    with TestClient(app) as client:
        login_response = client.post(
            "/api/v1/auth/login",
            json={"documentNumber": "admin", "password": "admin"},
        )
        access_token = login_response.json()["tokens"]["accessToken"]
        me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access_token}"})
        admin_id = me.json()["id"]

        delete_response = client.delete(
            f"/api/v1/users/{admin_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )

        assert delete_response.status_code == 403


def test_admin_can_delete_other_user() -> None:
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
                "fullName": "Usuario borrable",
                "documentNumber": doc,
                "documentType": "CC",
                "email": f"borrar-{doc}@nssc.com",
                "phone": "",
                "roleId": "role-prof-zonal",
                "initialPassword": doc,
            },
        )
        user_id = create_response.json()["id"]

        delete_response = client.delete(
            f"/api/v1/users/{user_id}",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        assert delete_response.status_code == 204

        list_response = client.get(
            "/api/v1/users",
            headers={"Authorization": f"Bearer {access_token}"},
        )
        ids = {user["id"] for user in list_response.json()}
        assert user_id not in ids
