from datetime import date, datetime, timezone

from fastapi import APIRouter, HTTPException, Query, status

from app.core.datastore import FirestoreStore, InMemoryStore
from app.core.dependencies import CurrentUserDependency, StoreDependency, get_role_or_404
from app.modules.users.router import serialize_user_response
from app.modules.users.schemas import UserResponse
from app.modules.vehicle_requests.schemas import (
    ServiceVehicleType,
    VehicleRequestCreate,
    VehicleRequestResponse,
    VehicleRequestUpdate,
)

router = APIRouter(prefix="/vehicle-requests", tags=["vehicle-requests"])

ROLE_PROF_OPERATIVO = "role-prof-zonal"


def _contact_from_user(user: dict) -> str:
    """Solo teléfono del profesional (solicitado)."""
    return (user.get("phone") or "").strip()


def _is_deleted(request: dict) -> bool:
    return bool(request.get("is_deleted", False))


def _can_delete_vehicle_requests(current_user: dict) -> bool:
    perms = set(current_user["role"].get("permissions") or [])
    return "vehicle_requests:delete" in perms


def _sees_all_vehicle_requests(current_user: dict) -> bool:
    """Administrador y auxiliar vehículos ven todas las solicitudes."""
    if _can_delete_vehicle_requests(current_user):
        return True
    role = current_user["role"]
    perms = set(role.get("permissions") or [])
    if "users:manage" in perms:
        return True
    if current_user.get("role_id") == "role-admin":
        return True
    if (role.get("name") or "").strip() == "Administrador":
        return True
    return False


def _soft_delete_defaults() -> dict:
    return {
        "is_deleted": False,
        "deleted_at": "",
        "deleted_by_user_id": "",
        "deleted_by_name": "",
    }


def _can_create_vehicle_requests(current_user: dict) -> bool:
    """Quien puede registrar nuevas solicitudes (líderes / admin)."""
    perms = set(current_user["role"].get("permissions") or [])
    if "users:manage" in perms:
        return True
    return "vehicle_requests:create" in perms


def _filter_vehicle_requests_for_list(current_user: dict, requests: list[dict]) -> list[dict]:
    """Admin: todas. Líder: las que registró. Profesional: las que le solicitaron sus líderes."""
    if _sees_all_vehicle_requests(current_user):
        return list(requests)
    uid = current_user["id"]
    if _can_create_vehicle_requests(current_user):
        return [r for r in requests if r.get("requester_user_id") == uid]
    return [r for r in requests if r.get("requested_for_user_id") == uid]


def _normalize_service_vehicle_type_display(raw: str) -> str:
    """Convierte valores legacy (p. ej. ``ServiceVehicleType.PICKUP_NO_DUMP``) a la etiqueta en español."""
    s = (raw or "").strip()
    if not s:
        return ""
    known_labels = {m.value for m in ServiceVehicleType}
    if s in known_labels:
        return s
    tail = s.split(".")[-1].strip()
    for m in ServiceVehicleType:
        if m.name == tail:
            return m.value
    return s


def _can_manage_vehicle_request(current_user: dict, request: dict) -> bool:
    if current_user["id"] == request.get("requester_user_id"):
        return True
    return _sees_all_vehicle_requests(current_user)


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
        service_vehicle_type=_normalize_service_vehicle_type_display(request.get("service_vehicle_type") or ""),
        purpose=request.get("purpose", "") or "",
        observations=request.get("observations", "") or "",
        is_deleted=_is_deleted(request),
        deleted_at=request.get("deleted_at") or "",
        deleted_by_user_id=request.get("deleted_by_user_id") or "",
        deleted_by_name=request.get("deleted_by_name") or "",
    )


@router.get("", response_model=list[VehicleRequestResponse])
def list_vehicle_requests(
    store: StoreDependency,
    current_user: CurrentUserDependency,
    include_deleted: bool = Query(default=False, alias="includeDeleted"),
):
    if include_deleted and not _can_delete_vehicle_requests(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para ver solicitudes dadas de baja.",
        )
    users_by_id = {user["id"]: user for user in store.list("users")}
    requests = store.list("vehicle_requests")
    requests = _filter_vehicle_requests_for_list(current_user, requests)
    if not include_deleted:
        requests = [r for r in requests if not _is_deleted(r)]
    return [serialize_request(request, users_by_id=users_by_id) for request in requests]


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
    if not _can_create_vehicle_requests(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para crear solicitudes de vehículo.",
        )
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
    contact = _contact_from_user(requested_for_user)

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
            **_soft_delete_defaults(),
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

    target_for_id = data.get("requested_for_user_id", request["requested_for_user_id"])
    target_user = store.get("users", target_for_id)
    if target_user:
        data["contact"] = _contact_from_user(target_user)

    updated = store.update("vehicle_requests", request_id, data)
    return serialize_request(updated, store=store)


@router.delete("/{request_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_vehicle_request(
    request_id: str,
    current_user: CurrentUserDependency,
    store: StoreDependency,
):
    """Baja lógica (soft delete). No se borra el documento en Firestore."""
    if not _can_delete_vehicle_requests(current_user):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tienes permiso para dar de baja solicitudes de vehículo.",
        )

    request = store.get("vehicle_requests", request_id)
    if not request:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Solicitud no encontrada.")

    if _is_deleted(request):
        return None

    deleted_at = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    store.update(
        "vehicle_requests",
        request_id,
        {
            "is_deleted": True,
            "deleted_at": deleted_at,
            "deleted_by_user_id": current_user["id"],
            "deleted_by_name": (current_user.get("full_name") or "").strip(),
        },
    )
    return None
