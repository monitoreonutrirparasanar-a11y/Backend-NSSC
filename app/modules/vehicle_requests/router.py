from datetime import date

from fastapi import APIRouter, HTTPException, status

from app.core.datastore import FirestoreStore, InMemoryStore
from app.core.dependencies import CurrentUserDependency, StoreDependency, get_role_or_404
from app.modules.users.router import serialize_user_response
from app.modules.users.schemas import UserResponse
from app.modules.vehicle_requests.schemas import (
    VehicleRequestCreate,
    VehicleRequestResponse,
    VehicleRequestUpdate,
)

router = APIRouter(prefix="/vehicle-requests", tags=["vehicle-requests"])

ROLE_PROF_OPERATIVO = "role-prof-zonal"


def _can_manage_vehicle_request(current_user: dict, request: dict) -> bool:
    if current_user["id"] == request.get("requester_user_id"):
        return True
    permissions = set(current_user["role"]["permissions"])
    return "users:manage" in permissions


def serialize_request(
    request: dict,
    *,
    users_by_id: dict[str, dict] | None = None,
    store: InMemoryStore | FirestoreStore | None = None,
) -> VehicleRequestResponse:
    if users_by_id is not None:
        requester = users_by_id.get(request["requester_user_id"])
        requested_for = users_by_id.get(request["requested_for_user_id"])
    else:
        assert store is not None
        requester = store.get("users", request["requester_user_id"])
        requested_for = store.get("users", request["requested_for_user_id"])
    return VehicleRequestResponse(
        id=request["id"],
        requester_user_id=request["requester_user_id"],
        requested_for_user_id=request["requested_for_user_id"],
        requester_name=requester["full_name"] if requester else "No disponible",
        requested_for_name=requested_for["full_name"] if requested_for else "No disponible",
        status=request["status"],
        request_date=request.get("request_date") or "",
        service_date=request["service_date"],
        service_start_time=request.get("service_start_time") or "",
        service_end_time=request.get("service_end_time") or "",
        origin=request["origin"],
        destination=request["destination"],
        contact=request.get("contact") or "",
        service_vehicle_type=request.get("service_vehicle_type") or "",
        purpose=request.get("purpose", "") or "",
        observations=request.get("observations", "") or "",
    )


@router.get("", response_model=list[VehicleRequestResponse])
def list_vehicle_requests(store: StoreDependency, _: CurrentUserDependency):
    users_by_id = {user["id"]: user for user in store.list("users")}
    return [serialize_request(request, users_by_id=users_by_id) for request in store.list("vehicle_requests")]


@router.get("/professional-candidates", response_model=list[UserResponse])
def list_professional_vehicle_candidates(
    store: StoreDependency,
    current_user: CurrentUserDependency,
):
    """Quien puede crear solicitudes de vehículo necesita este listado sin permiso `users:manage`."""
    perms = set(current_user["role"]["permissions"])
    if "vehicle_requests:create" not in perms and "users:manage" not in perms:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para listar profesionales de solicitud.",
        )
    current_level = current_user["role"]["hierarchy_level"]
    roles_by_id = {r["id"]: r for r in store.list("roles")}
    candidates: list[UserResponse] = []
    for user in store.list("users"):
        if not user.get("is_active", True):
            continue
        if user.get("role_id") != ROLE_PROF_OPERATIVO:
            continue
        role = roles_by_id.get(user["role_id"])
        if not role:
            continue
        if role["hierarchy_level"] <= current_level:
            continue
        candidates.append(serialize_user_response(user, role))
    candidates.sort(key=lambda r: (r.full_name or "").lower())
    return candidates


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

    today = date.today().isoformat()
    request_date = (payload.request_date or "").strip() or today
    service_date = (payload.service_date or "").strip() or today
    origin = (payload.origin or "").strip() or "Medellín"
    purpose = (payload.purpose or "").strip() or "Solicitud de vehículo"
    service_start_time = (payload.service_start_time or "").strip()
    service_end_time = (payload.service_end_time or "").strip()
    contact = (payload.contact or "").strip()

    vehicle_request = store.create(
        "vehicle_requests",
        {
            "requester_user_id": current_user["id"],
            "requested_for_user_id": payload.requested_for_user_id,
            "status": "Creada",
            "request_date": request_date,
            "service_date": service_date,
            "service_start_time": service_start_time,
            "service_end_time": service_end_time,
            "origin": origin,
            "destination": payload.destination,
            "contact": contact,
            "service_vehicle_type": str(payload.service_vehicle_type),
            "purpose": purpose,
            "observations": payload.observations,
        },
    )
    return serialize_request(vehicle_request, store=store)


@router.patch("/{request_id}", response_model=VehicleRequestResponse)
def update_vehicle_request(
    request_id: str,
    payload: VehicleRequestUpdate,
    current_user: CurrentUserDependency,
    store: StoreDependency,
):
    request = store.get("vehicle_requests", request_id)
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Solicitud no encontrada.")

    if not _can_manage_vehicle_request(current_user, request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para editar esta solicitud.",
        )

    data = payload.model_dump(exclude_none=True)
    new_requested_for = data.get("requested_for_user_id", request["requested_for_user_id"])
    if new_requested_for != request["requested_for_user_id"]:
        requested_for_user = store.get("users", new_requested_for)
        if not requested_for_user:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario destino no encontrado.")
        current_role = current_user["role"]
        requested_for_role = get_role_or_404(store, requested_for_user["role_id"])
        if current_role["hierarchy_level"] >= requested_for_role["hierarchy_level"]:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Solo puedes asignar solicitudes a usuarios de menor rango.",
            )

    updated = store.update("vehicle_requests", request_id, data)
    return serialize_request(updated, store=store)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle_request(
    request_id: str,
    current_user: CurrentUserDependency,
    store: StoreDependency,
):
    request = store.get("vehicle_requests", request_id)
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Solicitud no encontrada.")

    if not _can_manage_vehicle_request(current_user, request):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permisos para eliminar esta solicitud.",
        )

    try:
        store.delete("vehicle_requests", request_id)
    except KeyError:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Solicitud no encontrada.") from None
    return None
