"""Si Firestore está vacío, crea roles y usuarios iniciales (incluye admin/admin y tablero/tablero).

Además sincroniza de forma idempotente roles y usuarios del catálogo NSSC
(líderes solicitantes + profesionales) cuando ya existe el administrador.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.seeds.bootstrap import build_seed_data

if TYPE_CHECKING:
    from app.core.datastore import FirestoreStore, InMemoryStore

# Incrementar cuando cambie el catálogo de roles/usuarios semilla (vuelve a sincronizar Firestore).
CATALOG_SEED_VERSION = "nssc-catalog-2026-05-22-auxiliar-vehiculos-v1"
_META_COLLECTION = "meta"
_META_DOC_ID = "catalog_seed"

_LEADER_ROLE_IDS = frozenset({"role-lider-solicita", "role-coord-general"})


def _delete_firestore_users_with_leader_roles(store: FirestoreStore) -> None:
    """Quita líderes/coordinadores anteriores para recrear el catálogo sin duplicados ni documentos viejos."""
    for user in store.list("users"):
        if user.get("role_id") in _LEADER_ROLE_IDS:
            store.delete("users", user["id"])


def _catalog_marker(store: FirestoreStore) -> dict | None:
    return store.get(_META_COLLECTION, _META_DOC_ID)


def _set_catalog_marker(store: FirestoreStore) -> None:
    payload = {"id": _META_DOC_ID, "version": CATALOG_SEED_VERSION}
    if store.get(_META_COLLECTION, _META_DOC_ID):
        store.update(_META_COLLECTION, _META_DOC_ID, {"version": CATALOG_SEED_VERSION})
    else:
        store.create(_META_COLLECTION, payload)


def _ensure_auxiliar_vehiculos_role(store: FirestoreStore) -> None:
    data = build_seed_data()
    role = data["roles"]["role-auxiliar-vehiculos"]
    existing = store.get("roles", role["id"])
    if not existing:
        store.create("roles", dict(role))
        return
    perms = set(existing.get("permissions") or [])
    needed = set(role["permissions"])
    if not needed.issubset(perms):
        store.update("roles", role["id"], {"permissions": sorted(perms | needed)})
    if existing.get("is_active") is not True:
        store.update("roles", role["id"], {"is_active": True})


def _ensure_tablero_dashboard_user(store: FirestoreStore) -> None:
    """Si falta el usuario de acceso al tablero web, lo crea (idempotente).

    Evita el caso en que el marcador de catálogo ya estaba al día y no se volvió a
    ejecutar la sincronización completa tras añadir ``user-tablero`` a la semilla.

    Corrige correos ``@nssc.local`` (rechazados por validación de email en Pydantic).
    """
    data = build_seed_data()
    tablero_seed = next(u for u in data["users"].values() if u.get("document_number") == "tablero")
    existing = store.find_one("users", "document_number", "tablero")
    if existing:
        bad_email = existing.get("email") in {"tablero@nssc.local", ""}
        if bad_email:
            store.update("users", existing["id"], {"email": tablero_seed["email"]})
        return
    store.create("users", dict(tablero_seed))


def _sync_catalog_to_firestore(store: FirestoreStore) -> None:
    data = build_seed_data()
    for role in data["roles"].values():
        if not store.get("roles", role["id"]):
            store.create("roles", dict(role))
    _delete_firestore_users_with_leader_roles(store)
    for user in data["users"].values():
        if store.find_one("users", "document_number", user["document_number"]):
            continue
        store.create("users", dict(user))
    _set_catalog_marker(store)


def ensure_firestore_seed(store: InMemoryStore | FirestoreStore) -> None:
    from app.core.datastore import FirestoreStore

    if not isinstance(store, FirestoreStore):
        return

    if not store.find_one("users", "document_number", "admin"):
        data = build_seed_data()
        for role in data["roles"].values():
            store.create("roles", dict(role))
        for user in data["users"].values():
            store.create("users", dict(user))
        _set_catalog_marker(store)
        return

    marker = _catalog_marker(store)
    if marker and marker.get("version") == CATALOG_SEED_VERSION:
        _ensure_auxiliar_vehiculos_role(store)
        _ensure_tablero_dashboard_user(store)
        return

    _sync_catalog_to_firestore(store)
    _ensure_auxiliar_vehiculos_role(store)
    _ensure_tablero_dashboard_user(store)
