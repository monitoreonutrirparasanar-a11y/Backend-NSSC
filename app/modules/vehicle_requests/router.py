from fastapi import APIRouter, HTTPException, status

from app.core.dependencies import CurrentUserDependency, StoreDependency, get_role_or_404
from app.modules.vehicle_requests.schemas import VehicleRequestCreate, VehicleRequestResponse

router = APIRouter(prefix="/vehicle-requests", tags=["vehicle-requests"])


def serialize_request(request: dict, store: StoreDependency) -> VehicleRequestResponse:
    requester = store.get("users", request["requester_user_id"])
    requested_for = store.get("users", request["requested_for_user_id"])
    return VehicleRequestResponse(
        id=request["id"],
        requester_name=requester["full_name"] if requester else "No disponible",
        requested_for_name=requested_for["full_name"] if requested_for else "No disponible",
        status=request["status"],
        service_date=request["service_date"],
        origin=request["origin"],
        destination=request["destination"],
    )


@router.get("", response_model=list[VehicleRequestResponse])
def list_vehicle_requests(store: StoreDependency, _: CurrentUserDependency):
    requests = store.list("vehicle_requests")
    return [serialize_request(request, store) for request in requests]


@router.post("", response_model=VehicleRequestResponse, status_code=status.HTTP_201_CREATED)
def create_vehicle_request(
    payload: VehicleRequestCreate,
    current_user: CurrentUserDependency,
    store: StoreDependency,
):
    requested_for_user = store.get("users", payload.requested_for_user_id)
    if not requested_for_user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario destino no encontrado.")

    current_role = current_user["role"]
    requested_for_role = get_role_or_404(store, requested_for_user["role_id"])
    if current_role["hierarchy_level"] >= requested_for_role["hierarchy_level"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo puedes solicitar vehículos para usuarios de menor rango.",
        )

    vehicle_request = store.create(
        "vehicle_requests",
        {
            "requester_user_id": current_user["id"],
            "requested_for_user_id": payload.requested_for_user_id,
            "status": "Creada",
            "service_date": payload.service_date,
            "origin": payload.origin,
            "destination": payload.destination,
            "purpose": payload.purpose,
            "observations": payload.observations,
        },
    )
    return serialize_request(vehicle_request, store)
