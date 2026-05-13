from copy import deepcopy

from app.core.security import hash_password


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
        "role-prof-zonal": {
            "id": "role-prof-zonal",
            "name": "Profesional integral zonal",
            "code": "PROF_ZONAL",
            "hierarchy_level": 3,
            "description": "Usuario operativo territorial.",
            "permissions": [],
            "is_active": True,
        },
    }

    users = {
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
        "user-maria-foronda": {
            "id": "user-maria-foronda",
            "full_name": "Maria Alejandra Foronda Velasquez",
            "document_type": "CC",
            "document_number": "3128231253",
            "email": "maria.foronda@nssc.com",
            "phone": "",
            "role_id": "role-prof-zonal",
            "password_hash": hash_password("3128231253"),
            "must_change_password": True,
            "is_active": True,
        },
        "user-juan-gallego": {
            "id": "user-juan-gallego",
            "full_name": "Juan Esteban Gallego Marin",
            "document_type": "CC",
            "document_number": "3125116854",
            "email": "juan.gallego@nssc.com",
            "phone": "",
            "role_id": "role-prof-zonal",
            "password_hash": hash_password("3125116854"),
            "must_change_password": True,
            "is_active": True,
        },
    }

    return deepcopy(
        {
            "roles": roles,
            "users": users,
            "vehicle_requests": {},
        }
    )
