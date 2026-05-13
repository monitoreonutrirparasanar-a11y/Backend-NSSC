from app.core.schema import CamelModel


class VehicleRequestCreate(CamelModel):
    requested_for_user_id: str
    service_date: str
    origin: str
    destination: str
    purpose: str
    observations: str = ""


class VehicleRequestResponse(CamelModel):
    id: str
    requester_name: str
    requested_for_name: str
    status: str
    service_date: str
    origin: str
    destination: str
