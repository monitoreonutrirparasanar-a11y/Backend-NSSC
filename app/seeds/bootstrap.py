from copy import deepcopy

from app.core.security import hash_password
from app.seeds.nssc_personnel import build_nssc_personnel_users


def build_seed_data() -> dict[str, dict[str, dict]]:
    roles = {
        "role-admin": {
            "id": "role-admin",
            "name": "Administrador",
            "code": "ADMIN",
            "hierarchy_level": 1,
            "description": "Administra usuarios, roles y configuración base.",
            "permissions": ["roles:manage", "users:manage", "vehicle_requests:create"],
            "is_active": True,
        },
        "role-coord-general": {
            "id": "role-coord-general",
            "name": "Coordinador general",
            "code": "COORD_GENERAL",
            "hierarchy_level": 2,
            "description": "Puede solicitar vehículos para personal de menor rango.",
            "permissions": ["vehicle_requests:create"],
            "is_active": True,
        },
        "role-lider-solicita": {
            "id": "role-lider-solicita",
            "name": "Personal que puede solicitar",
            "code": "SOLICITA_VEHIC",
            "hierarchy_level": 2,
            "description": "Líderes y coordinadores que registran solicitudes para personal operativo.",
            "permissions": ["vehicle_requests:create"],
            "is_active": True,
        },
        "role-prof-zonal": {
            "id": "role-prof-zonal",
            "name": "Profesional operativo (solicitado)",
            "code": "PROF_OPERATIVO",
            "hierarchy_level": 3,
            "description": "Personal a quien se le puede solicitar transporte u otros trámites logísticos.",
            "permissions": [],
            "is_active": True,
        },
        "role-auxiliar-vehiculos": {
            "id": "role-auxiliar-vehiculos",
            "name": "Auxiliar vehículos",
            "code": "AUX_VEHICULOS",
            "hierarchy_level": 2,
            "description": (
                "Consulta todas las solicitudes de vehículo y aplica baja lógica (soft delete). "
                "Los datos no se eliminan del sistema."
            ),
            "permissions": ["vehicle_requests:delete"],
            "is_active": True,
        },
    }

    users: dict[str, dict] = {
        "user-admin": {
            "id": "user-admin",
            "full_name": "Administrador inicial",
            "document_type": "N/A",
            "document_number": "admin",
            "email": "admin@nssc.com",
            "phone": "",
            "role_id": "role-admin",
            "password_hash": hash_password("admin"),
            "must_change_password": False,
            "is_active": True,
        },
        "user-tablero": {
            "id": "user-tablero",
            "full_name": "Acceso tablero (resumen solicitudes)",
            "document_type": "N/A",
            "document_number": "tablero",
            "email": "tablero@nssc.com",
            "phone": "",
            "role_id": "role-admin",
            "password_hash": hash_password("tablero"),
            "must_change_password": False,
            "is_active": True,
        },
    }
    users.update(build_nssc_personnel_users())

    return deepcopy(
        {
            "roles": roles,
            "users": users,
            "vehicle_requests": {},
        }
    )
