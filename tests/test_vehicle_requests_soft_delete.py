from fastapi.testclient import TestClient

from app.core.datastore import get_store
from app.core.security import hash_password
from app.main import app


def _login(client: TestClient, document_number: str, password: str) -> str:
    response = client.post(
        "/api/v1/auth/login",
        json={"documentNumber": document_number, "password": password},
    )
    assert response.status_code == 200
    return response.json()["tokens"]["accessToken"]


def test_admin_cannot_soft_delete_vehicle_request() -> None:
    get_store.cache_clear()
    with TestClient(app) as client:
        token = _login(client, "admin", "admin")
        response = client.delete(
            "/api/v1/vehicle-requests/cualquier-id",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert response.status_code == 403


def test_auxiliar_sees_all_and_soft_deletes() -> None:
    get_store.cache_clear()
    store = get_store()
    store.create(
        "users",
        {
            "id": "user-aux-test",
            "full_name": "Auxiliar prueba",
            "document_type": "CC",
            "document_number": "auxtest",
            "email": "auxtest@nssc.com",
            "phone": "3000000000",
            "role_id": "role-auxiliar-vehiculos",
            "must_change_password": False,
            "is_active": True,
            "password_hash": hash_password("auxtest"),
        },
    )
    created = store.create(
        "vehicle_requests",
        {
            "requester_user_id": "user-admin",
            "requested_for_user_id": "user-3193589953",
            "status": "Creada",
            "request_date": "2026-05-01",
            "service_date": "2026-05-02",
            "service_start_time": "08:00",
            "service_end_time": "12:00",
            "origin": "Medellín",
            "destination": "Bello",
            "contact": "300",
            "service_vehicle_type": "Camioneta sin volco",
            "purpose": "Prueba",
            "observations": "",
            "is_deleted": False,
            "deleted_at": "",
            "deleted_by_user_id": "",
            "deleted_by_name": "",
        },
    )
    request_id = created["id"]

    with TestClient(app) as client:
        token = _login(client, "auxtest", "auxtest")
        headers = {"Authorization": f"Bearer {token}"}

        listed = client.get("/api/v1/vehicle-requests", headers=headers)
        assert listed.status_code == 200
        ids = {item["id"] for item in listed.json()}
        assert request_id in ids

        deleted = client.delete(f"/api/v1/vehicle-requests/{request_id}", headers=headers)
        assert deleted.status_code == 204

        after_delete = client.get("/api/v1/vehicle-requests", headers=headers)
        assert all(not item["isDeleted"] for item in after_delete.json())

        doc = store.get("vehicle_requests", request_id)
        assert doc is not None
        assert doc["is_deleted"] is True
        assert doc["deleted_by_user_id"] == "user-aux-test"

        with_deleted = client.get(
            "/api/v1/vehicle-requests?includeDeleted=true",
            headers=headers,
        )
        assert with_deleted.status_code == 200
        match = next((r for r in with_deleted.json() if r["id"] == request_id), None)
        assert match is not None
        assert match["isDeleted"] is True
