from enum import Enum

from app.core.schema import CamelModel


class ServiceVehicleType(str, Enum):
    """Tipo de unidad solicitada por el líder zonal."""

    PICKUP_WITH_DUMP = "Camioneta con volco"
    PICKUP_NO_DUMP = "Camioneta sin volco"
    TRUCK = "Camión"


class VehicleRequestCreate(CamelModel):
    """Crea solicitud; varios campos tienen valor por defecto en el servidor si vienen vacíos."""

    requested_for_user_id: str
    destination: str
    service_vehicle_type: ServiceVehicleType
    contact: str = ""
    request_date: str = ""
    service_date: str = ""
    service_start_time: str = ""
    service_end_time: str = ""
    origin: str = ""
    purpose: str = ""
    observations: str = ""


class VehicleRequestUpdate(CamelModel):
    requested_for_user_id: str | None = None
    request_date: str | None = None
    service_date: str | None = None
    service_start_time: str | None = None
    service_end_time: str | None = None
    service_vehicle_type: ServiceVehicleType | None = None
    origin: str | None = None
    destination: str | None = None
    contact: str | None = None
    purpose: str | None = None
    observations: str | None = None
    status: str | None = None


class VehicleRequestResponse(CamelModel):
    id: str
    requester_user_id: str
    requested_for_user_id: str
    requester_name: str
    requested_for_name: str
    status: str
    request_date: str = ""
    service_date: str
    service_start_time: str = ""
    service_end_time: str = ""
    origin: str
    destination: str
    contact: str = ""
    service_vehicle_type: str = ""
    purpose: str = ""
    observations: str = ""
    is_deleted: bool = False
    deleted_at: str = ""
    deleted_by_user_id: str = ""
    deleted_by_name: str = ""
