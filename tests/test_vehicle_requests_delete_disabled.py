from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_vehicle_request_delete_is_forbidden() -> None:
    login = client.post(
        "/api/v1/auth/login",
        json={"document_number": "admin", "password": "admin"},
    )
    assert login.status_code == 200
    token = login.json()["tokens"]["accessToken"]

    response = client.delete(
        "/api/v1/vehicle-requests/cualquier-id",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 403
    assert "Firebase" in response.json()["detail"]
