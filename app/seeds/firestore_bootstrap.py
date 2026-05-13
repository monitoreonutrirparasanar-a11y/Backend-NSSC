"""Si Firestore está vacío, crea roles y usuarios iniciales (incluye admin/admin)."""

from __future__ import annotations

from typing import TYPE_CHECKING

from app.seeds.bootstrap import build_seed_data

if TYPE_CHECKING:
    from app.core.datastore import FirestoreStore, InMemoryStore


def ensure_firestore_seed(store: InMemoryStore | FirestoreStore) -> None:
    from app.core.datastore import FirestoreStore

    if not isinstance(store, FirestoreStore):
        return

    if store.find_one("users", "document_number", "admin"):
        return

    data = build_seed_data()
    for role in data["roles"].values():
        store.create("roles", dict(role))
    for user in data["users"].values():
        store.create("users", dict(user))
