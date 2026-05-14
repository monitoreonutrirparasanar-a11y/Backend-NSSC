"""Si Firestore está vacío, crea roles y usuarios iniciales (incluye admin/admin).

Además sincroniza de forma idempotente roles y usuarios del catálogo NSSC
(líderes solicitantes + profesionales) cuando ya existe el administrador.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.seeds.bootstrap import build_seed_data

if TYPE_CHECKING:
    from app.core.datastore import FirestoreStore, InMemoryStore

# Incrementar cuando cambie el catálogo de roles/usuarios semilla (vuelve a sincronizar Firestore).
CATALOG_SEED_VERSION = "nssc-catalog-2026-05-14-v1"
_META_COLLECTION = "meta"
_META_DOC_ID = "catalog_seed"


def _catalog_marker(store: FirestoreStore) -> dict | None:
    return store.get(_META_COLLECTION, _META_DOC_ID)


def _set_catalog_marker(store: FirestoreStore) -> None:
    payload = {"id": _META_DOC_ID, "version": CATALOG_SEED_VERSION}
    if store.get(_META_COLLECTION, _META_DOC_ID):
        store.update(_META_COLLECTION, _META_DOC_ID, {"version": CATALOG_SEED_VERSION})
    else:
        store.create(_META_COLLECTION, payload)


def _sync_catalog_to_firestore(store: FirestoreStore) -> None:
    data = build_seed_data()
    for role in data["roles"].values():
        if not store.get("roles", role["id"]):
            store.create("roles", dict(role))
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
        return

    _sync_catalog_to_firestore(store)
